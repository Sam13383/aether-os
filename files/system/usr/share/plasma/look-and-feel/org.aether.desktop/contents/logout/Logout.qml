import QtQuick
import QtQuick.Layouts

Item {
    id: root
    focus: true

    signal logoutRequested()
    signal haltRequested()
    signal rebootRequested()
    signal suspendRequested(int spdMethod)
    signal cancelRequested()

    Keys.onEscapePressed: root.cancelRequested()

    // Soft full-screen matte frosted glass scrim
    Rectangle {
        anchors.fill: parent
        color: "#A8DCE4F0"
        opacity: 0.0
        NumberAnimation on opacity { from: 0.0; to: 1.0; duration: 220; easing.type: Easing.OutCubic; running: true }

        MouseArea {
            anchors.fill: parent
            onClicked: root.cancelRequested()
        }
    }

    // Centered matte frosted glass action card
    Rectangle {
        id: card
        anchors.centerIn: parent
        width: Math.min(parent.width - 48, 520)
        height: contentCol.implicitHeight + 56
        radius: 26
        color: "#ECFCFDFF"
        border.color: "#180F172A"
        border.width: 1
        opacity: 0.0
        scale: 0.96

        NumberAnimation on opacity { from: 0.0; to: 1.0; duration: 240; easing.type: Easing.OutCubic; running: true }
        NumberAnimation on scale { from: 0.96; to: 1.0; duration: 240; easing.type: Easing.OutCubic; running: true }

        // Crisp 1px inner white architectural rim
        Rectangle {
            anchors.fill: parent
            anchors.margins: 1
            radius: 25
            color: "transparent"
            border.color: "#CCFFFFFF"
            border.width: 1
        }

        ColumnLayout {
            id: contentCol
            anchors.centerIn: parent
            width: parent.width - 56
            spacing: 24

            ColumnLayout {
                Layout.alignment: Qt.AlignHCenter
                spacing: 4

                Text {
                    Layout.alignment: Qt.AlignHCenter
                    text: "Aether OS"
                    color: "#6E6E73"
                    font.family: "Inter"
                    font.pixelSize: 11.5
                    font.weight: Font.DemiBold
                    font.letterSpacing: 1.8
                }

                Text {
                    Layout.alignment: Qt.AlignHCenter
                    text: "Sitzung beenden"
                    color: "#1D1D1F"
                    font.family: "Inter"
                    font.pixelSize: 21
                    font.weight: Font.SemiBold
                }
            }

            RowLayout {
                Layout.alignment: Qt.AlignHCenter
                spacing: 22

                // Suspend / Ruhezustand
                Column {
                    visible: typeof canSuspend === "undefined" ? true : canSuspend
                    spacing: 8
                    Rectangle {
                        width: 64; height: 64; radius: 32
                        anchors.horizontalCenter: parent.horizontalCenter
                        color: suspendArea.containsMouse ? "#FFFFFF" : "#D6F3F6FA"
                        border.color: suspendArea.containsMouse ? "#66007AFF" : "#1A0F172A"
                        border.width: suspendArea.containsMouse ? 1.5 : 1
                        scale: suspendArea.pressed ? 0.95 : 1.0
                        Behavior on scale { NumberAnimation { duration: 110 } }
                        Text { anchors.centerIn: parent; text: "☾"; color: "#1D1D1F"; font.pixelSize: 24 }
                        MouseArea {
                            id: suspendArea
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.suspendRequested(2)
                        }
                    }
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: "Ruhezustand"
                        color: "#1D1D1F"
                        font.family: "Inter"
                        font.pixelSize: 12
                        font.weight: Font.Medium
                    }
                }

                // Logout / Abmelden
                Column {
                    visible: typeof canLogout === "undefined" ? true : canLogout
                    spacing: 8
                    Rectangle {
                        width: 64; height: 64; radius: 32
                        anchors.horizontalCenter: parent.horizontalCenter
                        color: logoutArea.containsMouse ? "#FFFFFF" : "#D6F3F6FA"
                        border.color: logoutArea.containsMouse ? "#66007AFF" : "#1A0F172A"
                        border.width: logoutArea.containsMouse ? 1.5 : 1
                        scale: logoutArea.pressed ? 0.95 : 1.0
                        Behavior on scale { NumberAnimation { duration: 110 } }
                        Text { anchors.centerIn: parent; text: "↪"; color: "#1D1D1F"; font.pixelSize: 24 }
                        MouseArea {
                            id: logoutArea
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.logoutRequested()
                        }
                    }
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: "Abmelden"
                        color: "#1D1D1F"
                        font.family: "Inter"
                        font.pixelSize: 12
                        font.weight: Font.Medium
                    }
                }

                // Reboot / Neustart
                Column {
                    visible: typeof canReboot === "undefined" ? true : canReboot
                    spacing: 8
                    Rectangle {
                        width: 64; height: 64; radius: 32
                        anchors.horizontalCenter: parent.horizontalCenter
                        color: rebootArea.containsMouse ? "#FFFFFF" : "#D6F3F6FA"
                        border.color: rebootArea.containsMouse ? "#66007AFF" : "#1A0F172A"
                        border.width: rebootArea.containsMouse ? 1.5 : 1
                        scale: rebootArea.pressed ? 0.95 : 1.0
                        Behavior on scale { NumberAnimation { duration: 110 } }
                        Text { anchors.centerIn: parent; text: "↻"; color: "#007AFF"; font.pixelSize: 26 }
                        MouseArea {
                            id: rebootArea
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.rebootRequested()
                        }
                    }
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: "Neustart"
                        color: "#1D1D1F"
                        font.family: "Inter"
                        font.pixelSize: 12
                        font.weight: Font.Medium
                    }
                }

                // Shutdown / Ausschalten
                Column {
                    visible: typeof canShutdown === "undefined" ? true : canShutdown
                    spacing: 8
                    Rectangle {
                        width: 64; height: 64; radius: 32
                        anchors.horizontalCenter: parent.horizontalCenter
                        color: haltArea.containsMouse ? "#FFF1F2" : "#D6F3F6FA"
                        border.color: haltArea.containsMouse ? "#88E11D48" : "#1A0F172A"
                        border.width: haltArea.containsMouse ? 1.5 : 1
                        scale: haltArea.pressed ? 0.95 : 1.0
                        Behavior on scale { NumberAnimation { duration: 110 } }
                        Text { anchors.centerIn: parent; text: "⏻"; color: "#E11D48"; font.pixelSize: 24 }
                        MouseArea {
                            id: haltArea
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.haltRequested()
                        }
                    }
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: "Ausschalten"
                        color: "#1D1D1F"
                        font.family: "Inter"
                        font.pixelSize: 12
                        font.weight: Font.Medium
                    }
                }
            }

            // Cancel pill button
            Rectangle {
                Layout.alignment: Qt.AlignHCenter
                width: 140; height: 36; radius: 18
                color: cancelArea.containsMouse ? "#FFFFFF" : "#D0F1F5F9"
                border.color: "#1A0F172A"
                border.width: 1
                Text {
                    anchors.centerIn: parent
                    text: "Abbrechen"
                    color: "#1D1D1F"
                    font.family: "Inter"
                    font.pixelSize: 12.5
                    font.weight: Font.Medium
                }
                MouseArea {
                    id: cancelArea
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.cancelRequested()
                }
            }
        }
    }
}
