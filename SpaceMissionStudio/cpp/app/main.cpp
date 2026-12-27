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

#include "run_window.h"

#include <QApplication>

int
main(int argc, char** argv)
{
    QApplication app(argc, argv);
    QApplication::setApplicationName(QStringLiteral("SpaceMissionStudio"));
    sms::RunWindow window(sms::EngineCommand::fromEnvironment());
    const QStringList arguments = QApplication::arguments();
    if (arguments.size() > 1) {
        window.openScenario(arguments.at(1));
    }
    window.show();
    return QApplication::exec();
}
