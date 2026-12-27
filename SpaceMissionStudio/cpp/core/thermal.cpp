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


#include "thermal.h"

#include <algorithm>
#include <cmath>
#include <utility>

namespace sms::thermal {

namespace {

constexpr double kSigma = 5.670374419e-8;    // [W/(m^2*K^4)] Stefan-Boltzmann, CODATA 2018
constexpr double kZeroC = 273.15;            // [K]
constexpr double kNewtonTolerance = 1.0e-7;  // [K]
constexpr int kNewtonIterations = 200;       //
constexpr double kLargestChange = 50.0;      // [K] damping far from the solution
constexpr double kFloor = 3.0;               // [K] a node with no heat at all settles here
/// [-] relative residual at which the conjugate gradients stop. Newton's own test ends the step, so its corrections
/// need no more digits than that: 1e-11, as in Python, gives the same temperatures to 1e-10 K and takes longer.
constexpr double kLinearTolerance = 1.0e-6;
constexpr std::size_t kInverseLimit = 300;   // nodes up to which an inverse is kept as the preconditioner
constexpr std::size_t kRefreshAfter = 3;     // iterations after which that inverse is made again

double
product(const Vector& a, const Vector& b)
{
    double sum = 0.0;
    for (std::size_t k = 0; k < a.size(); ++k) {
        sum += a[k] * b[k];
    }
    return sum;
}

/// `(diag(diagonal) + L) x = rhs`, L the Laplacian of the links: conjugate gradients, with the inverse of a recent
/// matrix as the preconditioner for up to kInverseLimit nodes, else the diagonal.
class LinkSolver
{
  public:
    explicit LinkSolver(std::size_t nodes)
      : nodes_(nodes)
      , sum_(nodes)
      , r_(nodes)
      , z_(nodes)
      , p_(nodes)
      , q_(nodes)
      , scale_(nodes)
    {
    }

    Outcome solve(const Vector& diagonal, const Links& links, const Vector& g, const Vector& rhs, Vector& x)
    {
        scale_ = diagonal;
        for (std::size_t k = 0; k < g.size(); ++k) {
            scale_[links.i[k]] += g[k];
            scale_[links.j[k]] += g[k];
        }
        for (double& value : scale_) {
            if (value <= 0.0) {
                return Outcome::LooseNode;
            }
            value = 1.0 / value;
        }
        const double size = std::sqrt(product(rhs, rhs));
        std::fill(x.begin(), x.end(), 0.0);
        if (size == 0.0) {
            return Outcome::Solved;
        }
        if (nodes_ <= kInverseLimit && stale_) {
            invert(diagonal, links, g);
        }
        r_ = rhs;
        precondition(r_, z_);
        p_ = z_;
        double rz = product(r_, z_);
        const auto limit = std::max<std::size_t>(2000, static_cast<std::size_t>(60.0 * std::sqrt(nodes_)));
        for (std::size_t count = 0; count < limit; ++count) {
            if (std::sqrt(product(r_, r_)) <= kLinearTolerance * size) {
                stale_ = stale_ || count > kRefreshAfter;
                return Outcome::Solved;
            }
            multiply(diagonal, links, g, p_, q_);
            const double pq = product(p_, q_);
            if (pq <= 0.0) {
                return Outcome::NotDefinite;
            }
            const double alpha = rz / pq;
            for (std::size_t k = 0; k < nodes_; ++k) {
                x[k] += alpha * p_[k];
                r_[k] -= alpha * q_[k];
            }
            precondition(r_, z_);
            const double next = product(r_, z_);
            const double beta = next / rz;
            for (std::size_t k = 0; k < nodes_; ++k) {
                p_[k] = z_[k] + beta * p_[k];
            }
            rz = next;
        }
        return std::sqrt(product(r_, r_)) <= 1.0e3 * kLinearTolerance * size ? Outcome::Solved
                                                                             : Outcome::NoLinearSolution;
    }

  private:
    static void multiply(const Vector& diagonal, const Links& links, const Vector& g, const Vector& x, Vector& out)
    {
        for (std::size_t k = 0; k < x.size(); ++k) {
            out[k] = diagonal[k] * x[k];
        }
        for (std::size_t k = 0; k < g.size(); ++k) {
            const double flow = g[k] * (x[links.j[k]] - x[links.i[k]]);
            out[links.i[k]] -= flow;
            out[links.j[k]] += flow;
        }
    }

    void precondition(const Vector& r, Vector& z)
    {
        if (nodes_ > kInverseLimit) {
            for (std::size_t k = 0; k < nodes_; ++k) {
                z[k] = r[k] * scale_[k];
            }
            return;
        }
        // In single precision, twice as fast: a preconditioner only has to be close. The residual is scaled to 1, so
        // that a small one keeps its digits. The inverse is symmetric: its rows, added up, run along the memory.
        double size = 0.0;
        for (const double value : r) {
            size = std::max(size, std::abs(value));
        }
        size = size > 0.0 ? size : 1.0;
        std::fill(sum_.begin(), sum_.end(), 0.0F);
        for (std::size_t row = 0; row < nodes_; ++row) {
            const float* of = inverse_.data() + row * nodes_;
            const auto by = static_cast<float>(r[row] / size);
            for (std::size_t k = 0; k < nodes_; ++k) {
                sum_[k] += by * of[k];
            }
        }
        for (std::size_t k = 0; k < nodes_; ++k) {
            z[k] = size * static_cast<double>(sum_[k]);
        }
    }

    /// Gauss-Jordan without pivoting: a positive definite matrix needs none.
    void invert(const Vector& diagonal, const Links& links, const Vector& g)
    {
        const std::size_t n = nodes_;
        Vector a(n * n, 0.0);
        for (std::size_t k = 0; k < n; ++k) {
            a[k * n + k] = diagonal[k];
        }
        for (std::size_t k = 0; k < g.size(); ++k) {
            const std::size_t i = links.i[k], j = links.j[k];
            a[i * n + i] += g[k];
            a[j * n + j] += g[k];
            a[i * n + j] -= g[k];
            a[j * n + i] -= g[k];
        }
        Vector pivotRow(n);
        for (std::size_t k = 0; k < n; ++k) {
            const double pivot = 1.0 / a[k * n + k];
            for (std::size_t c = 0; c < n; ++c) {
                pivotRow[c] = a[k * n + c] * pivot;
            }
            for (std::size_t row = 0; row < n; ++row) {
                if (row == k) {
                    continue;
                }
                double* of = a.data() + row * n;
                const double by = of[k];
                for (std::size_t c = 0; c < n; ++c) {
                    of[c] -= by * pivotRow[c];
                }
                of[k] = -by * pivot;
            }
            std::copy(pivotRow.begin(), pivotRow.end(), a.begin() + static_cast<std::ptrdiff_t>(k * n));
            a[k * n + k] = pivot;
        }
        inverse_.resize(n * n);
        for (std::size_t i = 0; i < n; ++i) { // symmetric to rounding
            for (std::size_t j = 0; j <= i; ++j) {
                inverse_[i * n + j] = inverse_[j * n + i] = static_cast<float>(0.5 * (a[i * n + j] + a[j * n + i]));
            }
        }
        stale_ = false;
    }

    std::size_t nodes_;
    bool stale_ = true;
    std::vector<float> inverse_;
    std::vector<float> sum_;
    Vector r_, z_, p_, q_, scale_;
};

/// `matrix x = rhs` by Gauss elimination with row pivoting; both are used up, `rhs` becomes `x`.
Outcome
solveFull(Vector& matrix, Vector& rhs)
{
    const std::size_t n = rhs.size();
    const auto at = [&](std::size_t row, std::size_t column) -> double& { return matrix[row * n + column]; };
    for (std::size_t k = 0; k < n; ++k) {
        std::size_t best = k;
        for (std::size_t row = k + 1; row < n; ++row) {
            if (std::abs(at(row, k)) > std::abs(at(best, k))) {
                best = row;
            }
        }
        if (at(best, k) == 0.0) {
            return Outcome::Singular;
        }
        if (best != k) {
            std::swap_ranges(&at(k, k), &at(k, 0) + n, &at(best, k));
            std::swap(rhs[k], rhs[best]);
        }
        for (std::size_t row = k + 1; row < n; ++row) {
            const double by = at(row, k) / at(k, k);
            if (by == 0.0) {
                continue;
            }
            for (std::size_t column = k + 1; column < n; ++column) {
                at(row, column) -= by * at(k, column);
            }
            rhs[row] -= by * rhs[k];
        }
    }
    for (std::size_t k = n; k-- > 0;) {
        for (std::size_t column = k + 1; column < n; ++column) {
            rhs[k] -= at(k, column) * rhs[column];
        }
        rhs[k] /= at(k, k);
    }
    return Outcome::Solved;
}

/// One network's steps: the storage between them.
class Stepper
{
  public:
    explicit Stepper(const Network& network)
      : net_(network)
      , fixed_(network.conductors.value.size() + network.pipes.size())
      , solver_(network.dense ? 0 : network.nodes)
      , residual_(network.nodes)
      , diagonal_(network.nodes)
      , delta_(network.nodes)
      , capacity_(network.capacitance_j_k)
      , enthalpy_(network.nodes)
    {
        const auto join = [this](std::size_t i, std::size_t j) {
            links_.i.push_back(i);
            links_.j.push_back(j);
        };
        for (std::size_t k = 0; k < net_.conductors.value.size(); ++k) {
            join(net_.conductors.i[k], net_.conductors.j[k]);
        }
        for (const HeatPipe& pipe : net_.pipes) {
            join(pipe.i, pipe.j);
        }
        for (std::size_t k = 0; k < net_.radiative.value.size(); ++k) {
            join(net_.radiative.i[k], net_.radiative.j[k]);
        }
        g_.resize(links_.i.size());
        std::copy(net_.conductors.value.begin(), net_.conductors.value.end(), g_.begin());
    }

    /// The conductances of a step, from the temperatures at its start; the heat pipes' states into `on`.
    void conduct(std::span<const double> t, std::span<std::uint8_t> on)
    {
        for (const ConductorTable& given : net_.conductorTables) {
            const std::size_t k = given.conductor;
            const double mean = 0.5 * (t[links_.i[k]] + t[links_.j[k]]) - kZeroC;
            g_[k] = given.conductivity.at(mean) * given.factor;
        }
        for (std::size_t k = 0; k < net_.pipes.size(); ++k) {
            const HeatPipe& pipe = net_.pipes[k];
            const double hot = std::max(t[pipe.i], t[pipe.j]);
            on[k] = pipe.low_k <= hot && hot <= pipe.high_k;
            g_[net_.conductors.value.size() + k] = on[k] != 0 ? pipe.on_w_k : pipe.off_w_k;
        }
    }

    bool storesByTable() const { return !net_.capacityTables.empty(); }

    void enthalpy(std::span<const double> t, Vector& out) const
    {
        for (std::size_t k = 0; k < net_.nodes; ++k) {
            out[k] = net_.capacitance_j_k[k] * t[k];
        }
        for (const CapacityTable& given : net_.capacityTables) {
            out[given.node] = given.mass_kg * net_.specificHeats[given.table].integral(t[given.node]);
        }
    }

    /// Newton's method on `rate (H(t) - H_base) = source - E t^4 + K t + R(t)`, from `t`. `base` is a temperature, or
    /// an enthalpy where a node stores heat by a table.
    Outcome newton(const Vector& base, const Vector& source, double rate, Vector& t)
    {
        for (int iteration = 0; iteration < kNewtonIterations; ++iteration) {
            if (storesByTable()) {
                enthalpy(t, enthalpy_);
                for (const CapacityTable& given : net_.capacityTables) {
                    capacity_[given.node] = given.mass_kg * net_.specificHeats[given.table].at(t[given.node]);
                }
            }
            for (std::size_t k = 0; k < net_.nodes; ++k) {
                const double t3 = t[k] * t[k] * t[k];
                const double stored = storesByTable() ? rate * (enthalpy_[k] - base[k])
                                                      : rate * net_.capacitance_j_k[k] * (t[k] - base[k]);
                residual_[k] = source[k] - net_.emission_w_k4[k] * t3 * t[k] - stored;
                diagonal_[k] = rate * capacity_[k] + 4.0 * net_.emission_w_k4[k] * t3;
            }
            for (std::size_t k = fixed_; k < g_.size(); ++k) { // a radiative link by its secant conductance
                const double ti = t[links_.i[k]], tj = t[links_.j[k]];
                g_[k] = kSigma * net_.radiative.value[k - fixed_] * (ti * ti + tj * tj) * (ti + tj);
            }
            for (std::size_t k = 0; k < g_.size(); ++k) {
                const double flow = g_[k] * (t[links_.j[k]] - t[links_.i[k]]);
                residual_[links_.i[k]] += flow;
                residual_[links_.j[k]] -= flow;
            }
            const Outcome solved =
                net_.dense ? full(t) : solver_.solve(diagonal_, links_, g_, residual_, delta_);
            if (solved != Outcome::Solved) {
                return solved;
            }
            double largest = 0.0;
            for (const double change : delta_) {
                largest = std::abs(change) <= largest ? largest : std::abs(change); // keeps a NaN
            }
            const double damping = largest > kLargestChange ? kLargestChange / largest : 1.0;
            bool settled = true;
            for (std::size_t k = 0; k < net_.nodes; ++k) {
                const double change = damping * delta_[k];
                t[k] = t[k] + change < kFloor ? kFloor : t[k] + change;
                settled = settled && (t[k] <= kFloor || std::abs(change) < kNewtonTolerance);
            }
            if (settled) {
                return Outcome::Solved;
            }
        }
        return Outcome::NewtonDidNotSettle;
    }

  private:
    /// The whole matrix, with the true derivative of the radiative links.
    Outcome full(const Vector& t)
    {
        const std::size_t n = net_.nodes;
        matrix_.assign(n * n, 0.0);
        for (std::size_t k = 0; k < n; ++k) {
            matrix_[k * n + k] = diagonal_[k];
        }
        for (std::size_t k = 0; k < g_.size(); ++k) {
            const std::size_t i = links_.i[k], j = links_.j[k];
            double di = g_[k], dj = g_[k];
            if (k >= fixed_) {
                const double c = 4.0 * kSigma * net_.radiative.value[k - fixed_];
                di = c * t[i] * t[i] * t[i];
                dj = c * t[j] * t[j] * t[j];
            }
            matrix_[i * n + i] += di;
            matrix_[i * n + j] -= dj;
            matrix_[j * n + j] += dj;
            matrix_[j * n + i] -= di;
        }
        delta_ = residual_;
        return solveFull(matrix_, delta_);
    }

    const Network& net_;
    std::size_t fixed_; // links before the radiative ones
    Links links_;       // conductors, heat pipes, radiative links; their conductances are in g_
    Vector g_;
    LinkSolver solver_;
    Vector residual_, diagonal_, delta_, capacity_, enthalpy_, matrix_;
};

/// The thermostats: which heaters are on.
class Thermostats
{
  public:
    Thermostats(const std::vector<Heater>& heaters, std::span<const std::uint8_t> on)
      : heaters_(heaters)
      , on_(heaters.size(), 0)
      , closed_(heaters.size(), 1)
    {
        std::copy(on.begin(), on.end(), on_.begin());
    }

    /// At the start a heater is on below its `on` set point, and else as it was.
    void start(std::span<const double> t, std::span<const double> setPoints)
    {
        for (std::size_t k = 0; k < heaters_.size(); ++k) {
            const double sensed = heaters_[k].sensed.of(t);
            on_[k] = sensed >= setPoints[2 * k] ? on_[k] : 1;
            backup(k, sensed);
        }
    }

    void step(std::span<const double> t, std::span<const double> setPoints)
    {
        for (std::size_t k = 0; k < heaters_.size(); ++k) {
            const double sensed = heaters_[k].sensed.of(t);
            if (sensed < setPoints[2 * k]) {
                on_[k] = 1;
            } else if (sensed > setPoints[2 * k + 1]) {
                on_[k] = 0;
            }
            backup(k, sensed);
        }
    }

    bool on(std::size_t k) const { return on_[k] != 0 && closed_[k] != 0; }

    void addPower(Vector& power) const
    {
        for (std::size_t k = 0; k < heaters_.size(); ++k) {
            const Heater& heater = heaters_[k];
            if (heater.always || on(k)) {
                for (std::size_t n = 0; n < heater.targets.nodes.size(); ++n) {
                    power[heater.targets.nodes[n]] += heater.power_w * heater.targets.weights[n];
                }
            }
        }
    }

  private:
    void backup(std::size_t k, double sensed)
    {
        const Heater& heater = heaters_[k];
        if (heater.failure != Heater::Failure::None) {
            on_[k] = heater.failure == Heater::Failure::StuckClosed;
        }
        if (heater.backup && sensed > heater.backup_off_k) {
            closed_[k] = 0;
        } else if (!heater.backup || sensed < heater.backup_on_k) {
            closed_[k] = 1;
        }
    }

    const std::vector<Heater>& heaters_;
    std::vector<std::uint8_t> on_;
    std::vector<std::uint8_t> closed_;
};

} // namespace

double
Table::at(double value) const
{
    if (value <= x.front()) {
        return y.front();
    }
    if (value >= x.back()) {
        return y.back();
    }
    const auto next = static_cast<std::size_t>(std::upper_bound(x.begin(), x.end(), value) - x.begin());
    const std::size_t k = next - 1;
    return y[k] + (y[next] - y[k]) / (x[next] - x[k]) * (value - x[k]);
}

double
Table::integral(double upper) const
{
    if (upper <= x.front()) {
        return y.front() * upper;
    }
    double total = y.front() * x.front();
    for (std::size_t k = 0; k + 1 < x.size(); ++k) {
        if (upper <= x[k + 1]) {
            const double value = y[k] + (y[k + 1] - y[k]) * (upper - x[k]) / (x[k + 1] - x[k]);
            return total + 0.5 * (y[k] + value) * (upper - x[k]);
        }
        total += 0.5 * (y[k] + y[k + 1]) * (x[k + 1] - x[k]);
    }
    return total + y.back() * (upper - x.back());
}

double
Weighted::of(std::span<const double> temperature_k) const
{
    double sum = 0.0;
    for (std::size_t k = 0; k < nodes.size(); ++k) {
        sum += temperature_k[nodes[k]] * weights[k];
    }
    return sum;
}

Report
integrate(const Network& network, const Course& course, const History& history)
{
    const std::size_t m = network.nodes, h = network.heaters.size(), p = network.pipes.size();
    const auto state = [&](std::size_t step) { return history.temperature_k.subspan(step * m, m); };
    const auto setPoints = [&](std::size_t step) { return course.set_points_k.subspan(step * h * 2, h * 2); };
    const auto time = course.time_s;

    std::copy(course.start_k.begin(), course.start_k.end(), state(0).begin());
    std::fill(history.pipe_on.begin(), history.pipe_on.end(), std::uint8_t{0});
    Thermostats thermostats(network.heaters, course.on);
    thermostats.start(course.start_k, setPoints(0));
    for (std::size_t k = 0; k < h; ++k) {
        history.heater_on[k] = thermostats.on(k);
    }

    Stepper stepper(network);
    Vector base(m), source(m), t(m), stored(m), storedBefore(m);
    for (std::size_t step = 1; step < time.size(); ++step) {
        const std::span<const double> previous = state(step - 1);
        const std::span<const double> earlier = step > 1 ? std::span<const double>(state(step - 2)) : course.before_k;
        thermostats.step(previous, setPoints(step - 1));
        stepper.conduct(previous, history.pipe_on.subspan(step * p, p));
        for (std::size_t k = 0; k < h; ++k) {
            history.heater_on[step * h + k] = thermostats.on(k);
        }
        for (std::size_t k = 0; k < m; ++k) {
            source[k] = course.absorbed_w[step * m + k] + network.dissipation_w[k];
        }
        thermostats.addPower(source);

        // Backward Euler, or variable-step BDF2 where the state one step earlier is known. A node that stores heat by
        // a table takes the same combination of its enthalpies.
        const double dt = time[step] - time[step - 1];
        double a0 = 1.0, now = 1.0, then = 0.0;
        if (!earlier.empty()) {
            const double w = dt / (step > 1 ? time[step - 1] - time[step - 2] : course.before_s);
            a0 = (1.0 + 2.0 * w) / (1.0 + w);
            now = (1.0 + w) / a0;
            then = w * w / (1.0 + w) / a0;
        }
        const auto combine = [&](std::span<const double> last, std::span<const double> before) {
            for (std::size_t k = 0; k < m; ++k) {
                base[k] = now * last[k] - (before.empty() ? 0.0 : then * before[k]);
            }
        };
        if (stepper.storesByTable()) {
            stepper.enthalpy(previous, stored);
            if (!earlier.empty()) {
                stepper.enthalpy(earlier, storedBefore);
            }
            combine(stored, earlier.empty() ? std::span<const double>{} : std::span<const double>(storedBefore));
        } else {
            combine(previous, earlier);
        }
        for (std::size_t k = 0; k < m; ++k) {
            t[k] = step == 1 ? previous[k] : std::max(2.0 * previous[k] - earlier[k], kFloor);
        }
        const Outcome outcome = stepper.newton(base, source, a0 / dt, t);
        if (outcome != Outcome::Solved) {
            return {outcome, step};
        }
        std::copy(t.begin(), t.end(), state(step).begin());
    }
    return {};
}

} // namespace sms::thermal
