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
// The lists of a spacecraft that are tables: its facets, solar arrays, slosh modes, arms and booms, instruments ...

#pragma once

#include "table_editor.h"

namespace sms {

TableEditor::Kind facetTable();
TableEditor::Kind gainTable();
TableEditor::Kind hingedSegmentTable();
TableEditor::Kind instrumentTable();
TableEditor::Kind roeTargetTable();
TableEditor::Kind slidingSegmentTable();
TableEditor::Kind sloshTable();
TableEditor::Kind solarArrayTable();

/// The button that replaces the facets with those of a box and a flat solar array (engine/facets.py's box_facets).
void addBoxGenerator(TableEditor* facets);
/// The fields that add a passively safe formation (engine/roe.py's safe_formation), and how close the orbits of the
/// selected target come.
void addSafeFormation(TableEditor* targets);

} // namespace sms
