import QtQuick 2.15
import SddmComponents 2.0

Rectangle {
    id: root
    width: 1920
    height: 1080
    color: "#06070B"

    property int userIndex: userModel.lastIndex >= 0 ? userModel.lastIndex : 0
    property int sessionIndex: sessionModel.lastIndex >= 0 ? sessionModel.lastIndex : 0
    property string errorMsg: ""

    function currentUserName() {
        if (userModel.count === 0) return "";
        return userModel.data(userModel.index(userIndex, 0), Qt.UserRole + 1) || "";
    }

    function currentUserRealName() {
        if (userModel.count === 0) return "Aether";
        var rn = userModel.data(userModel.index(userIndex, 0), Qt.UserRole + 2);
        return (rn && rn.length > 0) ? rn : currentUserName();
    }

    function doLogin() {
        var u = userInput.visible ? userInput.text : currentUserName();
        if (!u || u.length === 0) return;
        errorMsg = "";
        sddm.login(u, passwordInput.text, sessionIndex);
    }

    Connections {
        target: sddm
        function onLoginFailed() {
            errorMsg = "Falsches Passwort – bitte erneut versuchen";
            passwordInput.text = "";
            shakeAnim.restart();
            passwordInput.forceActiveFocus();
        }
        function onLoginSucceeded() {
            errorMsg = "";
        }
    }

    // 4K Liquid Glass obsidian-silk wallpaper
    Image {
        id: bgImage
        anchors.fill: parent
        source: config.background || "/usr/share/wallpapers/AetherMatte/contents/images/3840x2160.png"
        fillMode: Image.PreserveAspectCrop
        smooth: true
        scale: 1.03
        opacity: 0.0

        NumberAnimation on opacity { from: 0.0; to: 1.0; duration: 750; easing.type: Easing.OutCubic }
        NumberAnimation on scale { from: 1.04; to: 1.0; duration: 950; easing.type: Easing.OutCubic }
    }

    // Subtle atmospheric vignette for crisp typography contrast
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#55050609" }
            GradientStop { position: 0.5; color: "#18050609" }
            GradientStop { position: 1.0; color: "#66050609" }
        }
    }

    // macOS-style Large Thin Clock & Date at Top
    Column {
        id: clockCol
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.top: parent.top
        anchors.topMargin: Math.max(52, root.height * 0.085)
        spacing: 6
        opacity: 0.0

        NumberAnimation on opacity { from: 0.0; to: 1.0; duration: 680; easing.type: Easing.OutCubic }

        Text {
            id: clockText
            anchors.horizontalCenter: parent.horizontalCenter
            color: "#F8FAFC"
            font.family: "Inter"
            font.pixelSize: 76
            font.weight: Font.ExtraLight
            font.letterSpacing: -2
            text: Qt.formatTime(new Date(), "HH:mm")
        }

        Text {
            id: dateText
            anchors.horizontalCenter: parent.horizontalCenter
            color: "#B4BCCB"
            font.family: "Inter"
            font.pixelSize: 15
            font.weight: Font.Normal
            font.letterSpacing: 0.4
            text: Qt.formatDate(new Date(), "dddd, d. MMMM yyyy")
        }

        Timer {
            interval: 1000
            running: true
            repeat: true
            onTriggered: {
                var now = new Date();
                clockText.text = Qt.formatTime(now, "HH:mm");
                dateText.text = Qt.formatDate(now, "dddd, d. MMMM yyyy");
            }
        }
    }

    // Outer Liquid Glass Specular Rim Wrapper
    Rectangle {
        id: loginCardFrame
        width: 364
        height: cardCol.implicitHeight + 62
        anchors.centerIn: parent
        anchors.verticalCenterOffset: 28
        radius: 24
        opacity: 0.0
        scale: 0.94

        // Specular glass border gradient (bright top light edge -> subtle bottom edge)
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#42FFFFFF" }
            GradientStop { position: 0.25; color: "#1CFFFFFF" }
            GradientStop { position: 1.0; color: "#12FFFFFF" }
        }

        ParallelAnimation {
            running: true
            NumberAnimation { target: loginCardFrame; property: "opacity"; from: 0.0; to: 1.0; duration: 620; easing.type: Easing.OutCubic }
            NumberAnimation { target: loginCardFrame; property: "scale"; from: 0.94; to: 1.0; duration: 680; easing.type: Easing.OutBack; easing.overshoot: 0.6 }
        }

        SequentialAnimation {
            id: shakeAnim
            NumberAnimation { target: loginCardFrame; property: "anchors.horizontalCenterOffset"; to: -10; duration: 55 }
            NumberAnimation { target: loginCardFrame; property: "anchors.horizontalCenterOffset"; to: 10; duration: 55 }
            NumberAnimation { target: loginCardFrame; property: "anchors.horizontalCenterOffset"; to: -6; duration: 50 }
            NumberAnimation { target: loginCardFrame; property: "anchors.horizontalCenterOffset"; to: 6; duration: 50 }
            NumberAnimation { target: loginCardFrame; property: "anchors.horizontalCenterOffset"; to: 0; duration: 45 }
        }

        // Translucent Frosted Liquid Glass Surface
        Rectangle {
            id: loginCard
            anchors.fill: parent
            anchors.margins: 1.2
            radius: 23
            color: "#B412141A"

            // Subtle upper specular glass sheen inside card
            Rectangle {
                anchors.top: parent.top
                anchors.left: parent.left
                anchors.right: parent.right
                height: 76
                radius: 23
                gradient: Gradient {
                    GradientStop { position: 0.0; color: "#1AFFFFFF" }
                    GradientStop { position: 1.0; color: "#00FFFFFF" }
                }
            }

            Column {
                id: cardCol
                anchors.centerIn: parent
                width: parent.width - 56
                spacing: 16

                // Frosted Glass Avatar Ring
                Rectangle {
                    width: 68; height: 68; radius: 34
                    anchors.horizontalCenter: parent.horizontalCenter
                    color: "#22FFFFFF"
                    border.color: "#38FFFFFF"
                    border.width: 1

                    Rectangle {
                        anchors.fill: parent
                        anchors.margins: 2
                        radius: 32
                        color: "#CC181B24"
                    }

                    Text {
                        anchors.centerIn: parent
                        text: currentUserRealName().substring(0, 1).toUpperCase()
                        color: "#F8FAFC"
                        font.family: "Inter"
                        font.pixelSize: 24
                        font.weight: Font.Medium
                    }
                }

                // User Name / Switcher
                Row {
                    anchors.horizontalCenter: parent.horizontalCenter
                    spacing: 10

                    Text {
                        text: currentUserRealName()
                        color: "#F8FAFC"
                        font.family: "Inter"
                        font.pixelSize: 18
                        font.weight: Font.Medium
                    }

                    Rectangle {
                        visible: userModel.count > 1
                        width: 24; height: 24; radius: 12
                        color: switchArea.containsMouse ? "#30FFFFFF" : "#18FFFFFF"
                        border.color: "#28FFFFFF"
                        anchors.verticalCenter: parent.verticalCenter
                        Behavior on color { ColorAnimation { duration: 140 } }
                        Text {
                            anchors.centerIn: parent
                            text: "⇄"
                            color: "#E2E8F0"
                            font.pixelSize: 11
                        }
                        MouseArea {
                            id: switchArea
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: userIndex = (userIndex + 1) % userModel.count
                        }
                    }
                }

                // Fallback manual username field only if userModel is empty
                Rectangle {
                    visible: userModel.count === 0
                    width: parent.width
                    height: 44
                    radius: 22
                    color: "#22FFFFFF"
                    border.color: userInput.activeFocus ? "#66FFFFFF" : "#24FFFFFF"
                    border.width: 1
                    Behavior on border.color { ColorAnimation { duration: 160 } }

                    TextInput {
                        id: userInput
                        anchors.fill: parent
                        anchors.leftMargin: 16
                        anchors.rightMargin: 16
                        verticalAlignment: TextInput.AlignVCenter
                        color: "#F8FAFC"
                        selectionColor: "#44FFFFFF"
                        font.family: "Inter"
                        font.pixelSize: 13
                        onAccepted: passwordInput.forceActiveFocus()
                    }
                }

                // Pill Liquid Glass Password Field + Submit Arrow
                Rectangle {
                    width: parent.width
                    height: 46
                    radius: 23
                    color: passwordInput.activeFocus ? "#22FFFFFF" : "#16FFFFFF"
                    border.color: passwordInput.activeFocus ? "#68FFFFFF" : "#26FFFFFF"
                    border.width: 1
                    Behavior on color { ColorAnimation { duration: 160 } }
                    Behavior on border.color { ColorAnimation { duration: 160 } }

                    TextInput {
                        id: passwordInput
                        anchors.left: parent.left
                        anchors.right: submitBtn.left
                        anchors.top: parent.top
                        anchors.bottom: parent.bottom
                        anchors.leftMargin: 18
                        anchors.rightMargin: 8
                        verticalAlignment: TextInput.AlignVCenter
                        echoMode: TextInput.Password
                        passwordCharacter: "●"
                        color: "#F8FAFC"
                        selectionColor: "#44FFFFFF"
                        font.family: "Inter"
                        font.pixelSize: 13.5
                        focus: true
                        onAccepted: doLogin()

                        Text {
                            anchors.fill: parent
                            verticalAlignment: Text.AlignVCenter
                            text: "Passwort eingeben"
                            color: "#8E96A8"
                            font.family: "Inter"
                            font.pixelSize: 13
                            visible: passwordInput.text.length === 0
                        }
                    }

                    Rectangle {
                        id: submitBtn
                        width: 32; height: 32; radius: 16
                        anchors.right: parent.right
                        anchors.rightMargin: 7
                        anchors.verticalCenter: parent.verticalCenter
                        color: submitMouse.containsMouse ? "#FFFFFF" : "#E8EDF5"
                        scale: submitMouse.pressed ? 0.92 : (submitMouse.containsMouse ? 1.05 : 1.0)
                        Behavior on scale { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
                        Behavior on color { ColorAnimation { duration: 140 } }

                        Text {
                            anchors.centerIn: parent
                            text: "→"
                            color: "#0A0B0F"
                            font.family: "Inter"
                            font.pixelSize: 15
                            font.weight: Font.Bold
                        }

                        MouseArea {
                            id: submitMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: doLogin()
                        }
                    }
                }

                // Smooth Error Message
                Text {
                    visible: errorMsg.length > 0
                    width: parent.width
                    horizontalAlignment: Text.AlignHCenter
                    text: errorMsg
                    color: "#E2E8F0"
                    font.family: "Inter"
                    font.pixelSize: 12
                }
            }
        }
    }

    // Bottom Floating Liquid Glass Control Pill (Session + Power)
    Rectangle {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 28
        width: bottomRow.implicitWidth + 36
        height: 38
        radius: 19
        color: "#8812141A"
        border.color: "#28FFFFFF"
        border.width: 1

        Row {
            id: bottomRow
            anchors.centerIn: parent
            spacing: 20

            Text {
                visible: sessionModel.count > 0
                text: sessionModel.data(sessionModel.index(sessionIndex, 0), Qt.UserRole + 4) || "Plasma (Wayland)"
                color: sessMouse.containsMouse ? "#FFFFFF" : "#A6B0C2"
                font.family: "Inter"
                font.pixelSize: 12
                Behavior on color { ColorAnimation { duration: 140 } }
                MouseArea {
                    id: sessMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: sessionIndex = (sessionIndex + 1) % sessionModel.count
                }
            }

            Text { text: "·"; color: "#44FFFFFF"; font.pixelSize: 12 }

            Text {
                text: "Ruhezustand"
                visible: sddm.canSuspend
                color: suspMouse.containsMouse ? "#FFFFFF" : "#A6B0C2"
                font.family: "Inter"
                font.pixelSize: 12
                Behavior on color { ColorAnimation { duration: 140 } }
                MouseArea {
                    id: suspMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: sddm.suspend()
                }
            }

            Text {
                text: "Neustart"
                visible: sddm.canReboot
                color: rebMouse.containsMouse ? "#FFFFFF" : "#A6B0C2"
                font.family: "Inter"
                font.pixelSize: 12
                Behavior on color { ColorAnimation { duration: 140 } }
                MouseArea {
                    id: rebMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: sddm.reboot()
                }
            }

            Text {
                text: "Ausschalten"
                visible: sddm.canPowerOff
                color: pwrMouse.containsMouse ? "#FFFFFF" : "#A6B0C2"
                font.family: "Inter"
                font.pixelSize: 12
                Behavior on color { ColorAnimation { duration: 140 } }
                MouseArea {
                    id: pwrMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: sddm.powerOff()
                }
            }
        }
    }

    Text {
        anchors.left: parent.left
        anchors.bottom: parent.bottom
        anchors.leftMargin: 28
        anchors.bottomMargin: 36
        text: "A E T H E R   O S"
        color: "#66E2E8F0"
        font.family: "Inter"
        font.pixelSize: 11
        font.letterSpacing: 3.5
    }

    Component.onCompleted: {
        passwordInput.forceActiveFocus();
    }
}
