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


// How long a message to another process and its answer take over two pipes
// without Python: what a link in C++ cannot go under. For the comparison with
// python_paths.py.

#include <algorithm>
#include <chrono>
#include <cstdio>
#include <vector>

#include <sys/wait.h>
#include <unistd.h>

namespace {

bool all(ssize_t (*move)(int, void*, size_t), int file, std::vector<char>& data) {
    size_t done = 0;
    while (done < data.size()) {
        const ssize_t part = move(file, data.data() + done, data.size() - done);
        if (part <= 0) return false;
        done += static_cast<size_t>(part);
    }
    return true;
}

ssize_t put(int file, void* data, size_t size) { return write(file, data, size); }

}  // namespace

int main() {
    int out[2], back[2];
    if (pipe(out) != 0 || pipe(back) != 0) return 1;
    std::vector<char> inputs(1100), outputs(400);  // [octets] about a step of template 07
    const pid_t child = fork();
    if (child < 0) return 1;
    if (child == 0) {
        close(out[1]);
        close(back[0]);
        while (all(read, out[0], inputs) && all(put, back[1], outputs)) {}
        _exit(0);
    }
    close(out[0]);
    close(back[1]);
    std::vector<double> trips;  // [ms]
    for (int step = 0; step < 600; ++step) {
        usleep(300);  // the time of the simulation between two steps
        const auto began = std::chrono::steady_clock::now();
        if (!all(put, out[1], inputs) || !all(read, back[0], outputs)) return 1;
        trips.push_back(std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - began).count());
    }
    close(out[1]);
    waitpid(child, nullptr, 0);
    std::sort(trips.begin(), trips.end());
    std::printf("over pipes, in C++: %zu, median %.3f, 99 %% %.3f, max %.3f ms\n", trips.size(),
                trips[trips.size() / 2], trips[trips.size() * 99 / 100], trips.back());
    return 0;
}
