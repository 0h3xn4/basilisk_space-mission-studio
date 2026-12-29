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

// Where a camera looks on the ground: the outline of its field of view on the body's ellipsoid, and the ground that
// the outline has covered so far (decisions FOV-1 to FOV-4). The same as spacemissionstudio/engine/footprint.py,
// which the 2D map uses: everything in the frame that turns with the body, kilometres.

#pragma once

#include "maths.h"
#include "mission_data.h"

#include <optional>
#include <utility>
#include <vector>

namespace sms {

struct Ellipsoid
{
    double equatorial = 0.0; ///< [km]
    double polar = 0.0;      ///< [km]
};

/// A spacecraft at a moment: its place [km] and the turn from its body axes, both in the body-fixed frame.
struct Standpoint
{
    Vec3 at;
    Turn turn;
};

/// The outline on the ground of what `look` sees from `from`: as many points as the look has, or none where it sees no
/// ground. A direction that misses the ground gives a point of the horizon inside the field of view.
std::vector<Vec3> groundOutline(const GroundLook& look, const Standpoint& from, const Ellipsoid& body);

/// Whether `look` sees the point `site` of the ground, whose unit vertical is `up`.
bool seesSite(const GroundLook& look, const Standpoint& from, const Vec3& site, const Vec3& up);

/// An outline with more points where two are so far apart that the straight line between them would dip below the ground.
std::vector<Vec3> dense(const std::vector<Vec3>& outline, const Ellipsoid& body);

/// The triangles, corner by corner, of the area inside an outline, small enough to follow the ground.
std::vector<Vec3> filled(const std::vector<Vec3>& outline, const Ellipsoid& body);

/// The triangles between an outline and the next one: what its edge passed over.
void addSwept(std::vector<Vec3>& to, const std::vector<Vec3>& before, const std::vector<Vec3>& after,
              const Ellipsoid& body);

/// The spacecraft at frame `k` of a run, and between it and the frame before (`part` 0 to 1).
std::optional<Standpoint> standpoint(const MissionData& data, const CraftData& craft, std::size_t k);

/// The ground covered by one look, frame after frame. It keeps no triangles, only how many each frame had.
class GroundStrip
{
  public:
    /// The triangles of the frames since the last call.
    std::vector<Vec3> grow(const MissionData& data, const CraftData& craft, const GroundLook& look);
    /// How many corners the frames up to `frame` have.
    std::size_t corners(std::size_t frame) const { return frame < corners_.size() ? corners_[frame] : 0; }
    std::size_t frames() const { return corners_.size(); }
    /// The outline the strip ends with at `frame`: from there to the outline of now is not in the triangles yet.
    std::vector<Vec3> end(std::size_t frame, const GroundLook& look, const Ellipsoid& body) const;

  private:
    std::vector<std::size_t> corners_;        ///< of the frames up to each one
    std::vector<std::optional<Standpoint>> ends_; ///< per frame: where the last outline was seen from
    std::vector<Vec3> last_;                  ///< that outline
    std::size_t all_ = 0;
};

} // namespace sms
