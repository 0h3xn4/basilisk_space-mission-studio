//
//  SpaceMissionStudio
//
//  Licensor: 0h3xn4 (https://github.com/0h3xn4)
//
//  Licensed under the EUPL
//
//  SPDX-License-Identifier: EUPL-1.2
//
//  The European Union Public Licence v. 1.2 is in the files LICENSE
//  (English) and LICENSE.de (German) of the SpaceMissionStudio folder and
//  of every package. Third-party components, each under its own licence,
//  are listed in THIRD_PARTY_NOTICES.
//

// Speaks to cFS as a peer of its Software Bus Network app (SBN) and measures
// the time from a request to its answer, for a comparison with CI_LAB and
// TO_LAB. The sample mission has a free place for it: processor 3, port 3236.
//
//     cfs_sbn_probe sbn <requests>
//     cfs_sbn_probe lab <requests>       (the same through CI_LAB and TO_LAB)
#include "cfs_link.hpp"

#include <algorithm>
#include <cstdio>
#include <cstdlib>

using namespace sms::cfs;

namespace {

constexpr std::uint16_t kTimeSendHk = 0x180D, kTimeHk = 0x0805;

void show(std::vector<double> values, int asked)
{
    std::sort(values.begin(), values.end());
    if (values.empty()) {
        std::printf("no answer\n");
        return;
    }
    std::printf("%d requests, %zu answers. Request to answer [ms]: min %.3f, median %.3f, 95 %% %.3f, max %.3f\n", asked,
                values.size(), values[0], values[values.size() / 2], values[values.size() * 95 / 100], values.back());
}

class Peer {
  public:
    Peer()
    {
        socket_ = ::socket(AF_INET, SOCK_DGRAM, 0);
        sockaddr_in here = local(3236);
        if (::bind(socket_, reinterpret_cast<const sockaddr*>(&here), sizeof here) != 0) {
            throw std::runtime_error("cannot use the port 3236");
        }
    }
    ~Peer()
    {
        send(0xA2, {});  // disconnect
        ::close(socket_);
    }

    void send(std::uint8_t type, const Bytes& data) const
    {
        Bytes out(13);
        put32(out.data(), static_cast<std::uint32_t>(data.size()));
        out[4] = type;
        put32(out.data() + 5, 3);     // processor
        put32(out.data() + 9, 0x42);  // spacecraft
        out.insert(out.end(), data.begin(), data.end());
        const sockaddr_in there = local(3234);
        ::sendto(socket_, out.data(), out.size(), 0, reinterpret_cast<const sockaddr*>(&there), sizeof there);
    }

    void subscribe(const std::vector<std::uint16_t>& ids) const
    {
        Bytes data(48);  // the version of the subscription protocol, then the entries
        std::strncpy(reinterpret_cast<char*>(data.data()), "$Id: 32a54edd67d8fa98bf1a0a1d500db842e60be122 $", 48);
        data.resize(50);
        put16(data.data() + 48, static_cast<unsigned>(ids.size()));
        for (std::uint16_t id : ids) {
            Bytes entry(6);
            put32(entry.data(), id);
            data.insert(data.end(), entry.begin(), entry.end());
        }
        send(0x01, data);
    }

    /// The type of the next message and its data, or -1 after the wait.
    int receive(int wait_ms, Bytes& data) const
    {
        pollfd one{socket_, POLLIN, 0};
        if (::poll(&one, 1, wait_ms) <= 0) {
            return -1;
        }
        data.resize(65536);
        const ssize_t size = ::recv(socket_, data.data(), data.size(), 0);
        if (size < 13) {
            return -1;
        }
        const int type = data[4];
        data.assign(data.begin() + 13, data.begin() + size);
        return type;
    }

  private:
    static void put32(std::uint8_t* at, std::uint32_t value)
    {
        put16(at, value >> 16);
        put16(at + 2, value & 0xFFFFu);
    }
    static sockaddr_in local(int port)
    {
        sockaddr_in address{};
        address.sin_family = AF_INET;
        address.sin_port = htons(static_cast<std::uint16_t>(port));
        address.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
        return address;
    }
    int socket_ = -1;
};

void through_sbn(int requests)
{
    Peer peer;
    peer.send(0xA1, {});  // announce
    peer.subscribe({kTimeHk});
    Bytes data;
    const std::int64_t start = monotonic_ns();
    while (monotonic_ns() - start < 2'000'000'000) {
        const int type = peer.receive(100, data);
        if (type >= 0) {
            std::printf("from SBN after %.0f ms: message type 0x%02X, %zu octets\n", static_cast<double>(monotonic_ns() - start) / 1e6,
                        static_cast<unsigned>(type), data.size());
        }
    }
    std::vector<double> times;
    for (int i = 0; i < requests; ++i) {
        std::this_thread::sleep_for(std::chrono::microseconds(13137));
        const std::int64_t before = monotonic_ns();
        peer.send(0x03, command(kTimeSendHk, 0, 0));
        while (monotonic_ns() - before < 1'000'000'000) {
            if (peer.receive(1000, data) == 0x03 && id_of(data) == kTimeHk) {
                times.push_back(static_cast<double>(monotonic_ns() - before) / 1e6);
                break;
            }
        }
    }
    show(times, requests);
}

void through_lab_apps(int requests)
{
    Link link(1234, 2234);
    char address[16] = "127.0.0.1";
    link.send(command(0x1880, 0, 6, address, sizeof address));
    std::this_thread::sleep_for(std::chrono::milliseconds(1200));
    std::vector<double> times;
    for (int i = 0; i < requests; ++i) {
        std::this_thread::sleep_for(std::chrono::microseconds(13137));
        link.take();
        const std::int64_t before = monotonic_ns();
        link.send(command(kTimeSendHk, 0, 0));
        if (const auto answer = link.wait_for(kTimeHk, before + 1'000'000'000)) {
            times.push_back(static_cast<double>(answer->at_ns - before) / 1e6);
        }
    }
    show(times, requests);
}

}  // namespace

int main(int count, char** words)
{
    const std::string what = count > 1 ? words[1] : "";
    const int requests = count > 2 ? std::atoi(words[2]) : 100;
    try {
        if (what == "sbn") {
            through_sbn(requests);
        } else if (what == "lab") {
            through_lab_apps(requests);
        } else {
            std::fprintf(stderr, "sbn or lab\n");
            return 2;
        }
    } catch (const std::exception& error) {
        std::fprintf(stderr, "%s\n", error.what());
        return 1;
    }
    return 0;
}
