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

// Rays against a spacecraft's 3D model, in the body frame: the port of model3d/raycast.py's Scene.nearest (its
// module text says how each shape is met). The simple shapes are met exactly, imported meshes by their triangles
// through a bounding-volume hierarchy.

#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <memory>
#include <span>
#include <vector>

namespace sms {

using Vec3 = std::array<double, 3>;
using Mat3 = std::array<double, 9>; // row by row

/// The parts of a model in one configuration, ready for rays. A scene does not change once its parts are in, so
/// several threads can ask it at the same time.
class Scene
{
  public:
    enum class Shape
    {
        Planes,   // a box, panel or prism: inside is n . x <= c for every plane
        Cylinder, // dims: radius, height [m]
        Cone,     // dims: base radius, height [m]; the base at -height / 2
        Sphere,   // dims: radius [m]
    };

    struct Bounds
    {
        Vec3 low;
        Vec3 high;
    };

    /// A mesh's triangles, sorted into a hierarchy of boxes. Several scenes can hold the same one.
    class Mesh
    {
      public:
        /// `corners`: nine numbers for each triangle, in the body frame.
        explicit Mesh(std::span<const double> corners);
        /// The nearest triangle the ray meets farther than `epsilon`, or infinity.
        double distance(const Vec3& origin, const Vec3& direction, double epsilon) const;

      private:
        struct Triangle
        {
            Vec3 a;
            Vec3 edge1;
            Vec3 edge2;
        };
        struct Node
        {
            Bounds bounds;
            std::int64_t left;  // -1 for a leaf
            std::int64_t right; // -1 for a leaf
            std::size_t start;
            std::size_t count;
        };
        std::vector<Triangle> triangles_; // each node's next to one another
        std::vector<Node> nodes_;
    };

    /// `rotation` and `position` map the part's own frame to the body frame.
    void addPlanes(const Bounds& bounds,
                   const Mat3& rotation,
                   const Vec3& position,
                   std::span<const double> normals,
                   std::span<const double> offsets);
    void addCurved(const Bounds& bounds,
                   const Mat3& rotation,
                   const Vec3& position,
                   Shape shape,
                   double radius_m,
                   double height_m);
    void addMesh(const Bounds& bounds, std::shared_ptr<const Mesh> mesh);

    /// Hits closer than this to a ray's start do not count, in units of the direction's length.
    void setEpsilon(double epsilon) { epsilon_ = epsilon; }

    std::size_t size() const { return parts_.size(); }

    struct Hit
    {
        double distance;   // in units of the direction's length; infinity for none
        std::int64_t part; // -1 for none
    };
    /// The first part the ray meets. Parts whose entry in `skip` (empty, or one for each part) is not 0 are ignored.
    Hit nearest(const Vec3& origin, const Vec3& direction, std::span<const std::uint8_t> skip) const;

  private:
    struct Plane
    {
        Vec3 normal;
        double offset;
    };
    struct Part
    {
        Bounds bounds;
        Mat3 rotation{};
        Vec3 position{};
        Shape shape{};
        double radius_m{};
        double height_m{};
        std::vector<Plane> planes{};
        std::shared_ptr<const Mesh> mesh{};
    };

    double distance(const Part& part, const Vec3& origin, const Vec3& direction) const;

    std::vector<Part> parts_;
    double epsilon_ = 0.0;
};

} // namespace sms
