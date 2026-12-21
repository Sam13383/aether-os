import QtQuick 2.15
import SddmComponents 2.0

Rectangle {
    id: root
    width: 1920
    height: 1080
    color: "#0A0A0B"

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
            passwordInput.forceActiveFocus();
        }
        function onLoginSucceeded() {
            errorMsg = "";
        }
    }

    // Matte architectural wallpaper
    Image {
        anchors.fill: parent
        source: config.background || "/usr/share/wallpapers/AetherMatte/contents/images/3840x2160.png"
        fillMode: Image.PreserveAspectCrop
        smooth: true
    }

    // Top Clock & Date
    Column {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.top: parent.top
        anchors.topMargin: Math.max(56, root.height * 0.09)
        spacing: 6

        Text {
            id: clockText
            anchors.horizontalCenter: parent.horizontalCenter
            color: "#F4F4F5"
            font.family: "Inter"
            font.pixelSize: 64
            font.weight: Font.ExtraLight
            font.letterSpacing: -1
            text: Qt.formatTime(new Date(), "HH:mm")
        }

        Text {
            id: dateText
            anchors.horizontalCenter: parent.horizontalCenter
            color: "#8E8E93"
            font.family: "Inter"
            font.pixelSize: 14
            font.weight: Font.Normal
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

    // Center Matte Login Card (Linear / modern macOS aesthetic, zero blur)
    Rectangle {
        id: loginCard
        width: 348
        height: cardCol.implicitHeight + 56
        anchors.centerIn: parent
        anchors.verticalCenterOffset: 24
        radius: 18
        color: "#121214"
        border.color: "#26262A"
        border.width: 1

        Column {
            id: cardCol
            anchors.centerIn: parent
            width: parent.width - 56
            spacing: 16

            // Minimal Aether Emblem + Avatar Circle
            Rectangle {
                width: 64; height: 64; radius: 32
                anchors.horizontalCenter: parent.horizontalCenter
                color: "#18181B"
                border.color: "#2D2D33"
                border.width: 1

                Text {
                    anchors.centerIn: parent
                    text: currentUserRealName().substring(0, 1).toUpperCase()
                    color: "#F4F4F5"
                    font.family: "Inter"
                    font.pixelSize: 22
                    font.weight: Font.Medium
                }
            }

            // User Name / Switcher
            Row {
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: 10

                Text {
                    text: currentUserRealName()
                    color: "#F4F4F5"
                    font.family: "Inter"
                    font.pixelSize: 17
                    font.weight: Font.Medium
                }

                Rectangle {
                    visible: userModel.count > 1
                    width: 22; height: 22; radius: 11
                    color: switchArea.containsMouse ? "#26262A" : "#18181B"
                    border.color: "#2D2D33"
                    anchors.verticalCenter: parent.verticalCenter
                    Text {
                        anchors.centerIn: parent
                        text: "⇄"
                        color: "#A1A1AA"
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
                height: 42
                radius: 10
                color: "#18181B"
                border.color: userInput.activeFocus ? "#52525B" : "#26262A"
                border.width: 1

                TextInput {
                    id: userInput
                    anchors.fill: parent
                    anchors.leftMargin: 14
                    anchors.rightMargin: 14
                    verticalAlignment: TextInput.AlignVCenter
                    color: "#F4F4F5"
                    selectionColor: "#3F3F46"
                    font.family: "Inter"
                    font.pixelSize: 13
                    onAccepted: passwordInput.forceActiveFocus()
                }
            }

            // Pill Password Input + Submit Arrow
            Rectangle {
                width: parent.width
                height: 44
                radius: 11
                color: "#18181B"
                border.color: passwordInput.activeFocus ? "#52525B" : "#26262A"
                border.width: 1

                TextInput {
                    id: passwordInput
                    anchors.left: parent.left
                    anchors.right: submitBtn.left
                    anchors.top: parent.top
                    anchors.bottom: parent.bottom
                    anchors.leftMargin: 14
                    anchors.rightMargin: 8
                    verticalAlignment: TextInput.AlignVCenter
                    echoMode: TextInput.Password
                    passwordCharacter: "●"
                    color: "#F4F4F5"
                    selectionColor: "#3F3F46"
                    font.family: "Inter"
                    font.pixelSize: 13
                    focus: true
                    onAccepted: doLogin()

                    Text {
                        anchors.fill: parent
                        verticalAlignment: Text.AlignVCenter
                        text: "Passwort"
                        color: "#71717A"
                        font.family: "Inter"
                        font.pixelSize: 13
                        visible: passwordInput.text.length === 0
                    }
                }

                Rectangle {
                    id: submitBtn
                    width: 30; height: 30; radius: 8
                    anchors.right: parent.right
                    anchors.rightMargin: 7
                    anchors.verticalCenter: parent.verticalCenter
                    color: submitMouse.containsMouse ? "#FFFFFF" : "#F4F4F5"

                    Text {
                        anchors.centerIn: parent
                        text: "→"
                        color: "#0A0A0B"
                        font.family: "Inter"
                        font.pixelSize: 14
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

            // Subtle Error Message
            Text {
                visible: errorMsg.length > 0
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                text: errorMsg
                color: "#D4D4D8"
                font.family: "Inter"
                font.pixelSize: 12
            }
        }
    }

    // Bottom Bar: Aether OS wordmark + Session + Power controls
    Row {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 32
        spacing: 24

        // Session toggle
        Text {
            visible: sessionModel.count > 0
            text: sessionModel.data(sessionModel.index(sessionIndex, 0), Qt.UserRole + 4) || "Plasma (Wayland)"
            color: sessMouse.containsMouse ? "#F4F4F5" : "#71717A"
            font.family: "Inter"
            font.pixelSize: 12
            MouseArea {
                id: sessMouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: sessionIndex = (sessionIndex + 1) % sessionModel.count
            }
        }

        Text { text: "·"; color: "#3F3F46"; font.pixelSize: 12 }

        Text {
            text: "Ruhezustand"
            visible: sddm.canSuspend
            color: suspMouse.containsMouse ? "#F4F4F5" : "#71717A"
            font.family: "Inter"
            font.pixelSize: 12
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
            color: rebMouse.containsMouse ? "#F4F4F5" : "#71717A"
            font.family: "Inter"
            font.pixelSize: 12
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
            color: pwrMouse.containsMouse ? "#F4F4F5" : "#71717A"
            font.family: "Inter"
            font.pixelSize: 12
            MouseArea {
                id: pwrMouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: sddm.powerOff()
            }
        }
    }

    Text {
        anchors.left: parent.left
        anchors.bottom: parent.bottom
        anchors.leftMargin: 28
        anchors.bottomMargin: 32
        text: "A E T H E R   O S"
        color: "#52525B"
        font.family: "Inter"
        font.pixelSize: 11
        font.letterSpacing: 3
    }

    Component.onCompleted: {
        passwordInput.forceActiveFocus();
    }
}
