import QtQuick 2.15
import SddmComponents 2.0

Rectangle {
    id: root
    width: 1920
    height: 1080
    color: "#E8EEF5"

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

    function userInitial() {
        var name = currentUserRealName();
        return (name && name.length > 0) ? name.charAt(0).toUpperCase() : "A";
    }

    function formatGermanDate(d) {
        var days = ["Sonntag", "Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag"];
        var months = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"];
        return days[d.getDay()] + ", " + d.getDate() + ". " + months[d.getMonth()];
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

    // Full-bleed 4K macOS Tahoe Light Liquid Glass wallpaper
    Image {
        id: bgImage
        anchors.fill: parent
        source: config.background || "background.png"
        fillMode: Image.PreserveAspectCrop
        smooth: true
        scale: 1.03
        opacity: 0.0

        NumberAnimation on opacity { from: 0.0; to: 1.0; duration: 700; easing.type: Easing.OutCubic }
        NumberAnimation on scale { from: 1.04; to: 1.0; duration: 900; easing.type: Easing.OutCubic }
    }

    // Subtle soft atmospheric scrim for top clock & bottom legibility
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#2E0F172A" }
            GradientStop { position: 0.35; color: "#00FFFFFF" }
            GradientStop { position: 0.72; color: "#08FFFFFF" }
            GradientStop { position: 1.0; color: "#240F172A" }
        }
    }

    // Large macOS Lock-Screen Clock & German Date at Top
    Column {
        id: clockCol
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.top: parent.top
        anchors.topMargin: Math.max(54, root.height * 0.085)
        spacing: 4
        opacity: 0.0

        NumberAnimation on opacity { from: 0.0; to: 1.0; duration: 650; easing.type: Easing.OutCubic }

        Item {
            width: clockMain.implicitWidth
            height: clockMain.implicitHeight
            anchors.horizontalCenter: parent.horizontalCenter

            Text {
                x: 0; y: 3
                text: clockMain.text
                color: "#380F172A"
                font.family: "Inter"
                font.pixelSize: 104
                font.weight: Font.Light
                font.letterSpacing: -3
            }

            Text {
                id: clockMain
                color: "#FFFFFF"
                font.family: "Inter"
                font.pixelSize: 104
                font.weight: Font.Light
                font.letterSpacing: -3
                text: Qt.formatTime(new Date(), "HH:mm")
            }
        }

        Item {
            width: dateMain.implicitWidth
            height: dateMain.implicitHeight
            anchors.horizontalCenter: parent.horizontalCenter

            Text {
                x: 0; y: 1.5
                text: dateMain.text
                color: "#380F172A"
                font.family: "Inter"
                font.pixelSize: 20
                font.weight: Font.Medium
                font.letterSpacing: 0.2
            }

            Text {
                id: dateMain
                color: "#F8FAFC"
                font.family: "Inter"
                font.pixelSize: 20
                font.weight: Font.Medium
                font.letterSpacing: 0.2
                text: root.formatGermanDate(new Date())
            }
        }

        Timer {
            interval: 1000
            running: true
            repeat: true
            onTriggered: {
                var now = new Date();
                clockMain.text = Qt.formatTime(now, "HH:mm");
                dateMain.text = root.formatGermanDate(now);
            }
        }
    }

    // Bottom-center Airy Frosted White Liquid Glass Login Card
    Rectangle {
        id: loginCard
        width: 344
        height: cardCol.implicitHeight + 48
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: powerRow.top
        anchors.bottomMargin: 34
        radius: 28
        color: "#DCF8FAFD"
        border.color: "#B8FFFFFF"
        border.width: 1.5
        opacity: 0.0
        scale: 0.96

        NumberAnimation on opacity { from: 0.0; to: 1.0; duration: 600; easing.type: Easing.OutCubic }
        NumberAnimation on scale { from: 0.96; to: 1.0; duration: 600; easing.type: Easing.OutCubic }

        // Soft inner top specular sheen
        Rectangle {
            anchors.top: parent.top
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.margins: 1.5
            height: parent.height * 0.48
            radius: 26
            gradient: Gradient {
                GradientStop { position: 0.0; color: "#4DFFFFFF" }
                GradientStop { position: 1.0; color: "#00FFFFFF" }
            }
        }

        SequentialAnimation {
            id: shakeAnim
            NumberAnimation { target: loginCard; property: "anchors.horizontalCenterOffset"; to: -10; duration: 48 }
            NumberAnimation { target: loginCard; property: "anchors.horizontalCenterOffset"; to: 10; duration: 48 }
            NumberAnimation { target: loginCard; property: "anchors.horizontalCenterOffset"; to: -6; duration: 45 }
            NumberAnimation { target: loginCard; property: "anchors.horizontalCenterOffset"; to: 6; duration: 45 }
            NumberAnimation { target: loginCard; property: "anchors.horizontalCenterOffset"; to: 0; duration: 40 }
        }

        Column {
            id: cardCol
            anchors.centerIn: parent
            width: parent.width - 48
            spacing: 14

            // Circular Avatar Badge
            Rectangle {
                width: 66
                height: 66
                radius: 33
                anchors.horizontalCenter: parent.horizontalCenter
                gradient: Gradient {
                    GradientStop { position: 0.0; color: "#38A8FF" }
                    GradientStop { position: 1.0; color: "#007AFF" }
                }
                border.color: "#E6FFFFFF"
                border.width: 2

                Text {
                    anchors.centerIn: parent
                    text: root.userInitial()
                    color: "#FFFFFF"
                    font.family: "Inter"
                    font.pixelSize: 26
                    font.weight: Font.DemiBold
                }
            }

            // Username + optional switcher
            Row {
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: 8

                Text {
                    text: root.currentUserRealName()
                    color: "#1D1D1F"
                    font.family: "Inter"
                    font.pixelSize: 18
                    font.weight: Font.SemiBold
                    anchors.verticalCenter: parent.verticalCenter
                }

                Rectangle {
                    visible: userModel.count > 1
                    width: 22; height: 22; radius: 11
                    color: "#66FFFFFF"
                    border.color: "#99FFFFFF"
                    anchors.verticalCenter: parent.verticalCenter
                    Text {
                        anchors.centerIn: parent
                        text: "›"
                        color: "#1D1D1F"
                        font.pixelSize: 14
                    }
                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: root.userIndex = (root.userIndex + 1) % userModel.count
                    }
                }
            }

            // Fallback username field only if userModel is empty
            Rectangle {
                visible: userModel.count === 0
                width: parent.width
                height: 40
                radius: 20
                color: "#C7FFFFFF"
                border.color: userInput.activeFocus ? "#007AFF" : "#A6FFFFFF"
                border.width: userInput.activeFocus ? 2 : 1

                TextInput {
                    id: userInput
                    anchors.fill: parent
                    anchors.leftMargin: 16
                    anchors.rightMargin: 16
                    verticalAlignment: TextInput.AlignVCenter
                    color: "#1D1D1F"
                    font.family: "Inter"
                    font.pixelSize: 14
                    clip: true
                    Keys.onReturnPressed: passwordInput.forceActiveFocus()
                    Keys.onEnterPressed: passwordInput.forceActiveFocus()

                    Text {
                        anchors.fill: parent
                        verticalAlignment: Text.AlignVCenter
                        text: "Benutzername"
                        color: "#6E6E73"
                        font: parent.font
                        visible: parent.text.length === 0
                    }
                }
            }

            // Sleek Frosted White Password Pill
            Rectangle {
                width: parent.width
                height: 42
                radius: 21
                color: "#C7FFFFFF"
                border.color: passwordInput.activeFocus ? "#007AFF" : "#B8FFFFFF"
                border.width: passwordInput.activeFocus ? 2 : 1.2

                TextInput {
                    id: passwordInput
                    anchors.left: parent.left
                    anchors.right: submitBtn.left
                    anchors.top: parent.top
                    anchors.bottom: parent.bottom
                    anchors.leftMargin: 16
                    anchors.rightMargin: 8
                    verticalAlignment: TextInput.AlignVCenter
                    echoMode: TextInput.Password
                    passwordCharacter: "•"
                    color: "#1D1D1F"
                    selectionColor: "#007AFF"
                    selectedTextColor: "#FFFFFF"
                    font.family: "Inter"
                    font.pixelSize: 14
                    clip: true
                    focus: true
                    Keys.onReturnPressed: root.doLogin()
                    Keys.onEnterPressed: root.doLogin()

                    Text {
                        anchors.fill: parent
                        verticalAlignment: Text.AlignVCenter
                        text: "Passwort eingeben"
                        color: "#6E6E73"
                        font.family: "Inter"
                        font.pixelSize: 13.5
                        visible: parent.text.length === 0
                    }
                }

                // Crisp circular submit arrow button
                Rectangle {
                    id: submitBtn
                    width: 30
                    height: 30
                    radius: 15
                    anchors.right: parent.right
                    anchors.rightMargin: 6
                    anchors.verticalCenter: parent.verticalCenter
                    color: submitMouse.pressed ? "#005EC4" : (submitMouse.containsMouse ? "#0A84FF" : "#007AFF")

                    Text {
                        anchors.centerIn: parent
                        text: "→"
                        color: "#FFFFFF"
                        font.family: "Inter"
                        font.pixelSize: 15
                        font.weight: Font.Bold
                    }

                    MouseArea {
                        id: submitMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: root.doLogin()
                    }
                }
            }

            // Error feedback
            Text {
                visible: root.errorMsg.length > 0
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                text: root.errorMsg
                color: "#D93025"
                font.family: "Inter"
                font.pixelSize: 12
                font.weight: Font.Medium
                wrapMode: Text.WordWrap
            }
        }
    }

    // Bottom Frosted Circular Power Buttons (Sleep, Restart, Shutdown)
    Row {
        id: powerRow
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 38
        spacing: 28

        // Sleep
        Column {
            spacing: 6
            Rectangle {
                width: 40; height: 40; radius: 20
                anchors.horizontalCenter: parent.horizontalCenter
                color: sleepMouse.containsMouse ? "#B8FFFFFF" : "#78FFFFFF"
                border.color: "#B8FFFFFF"
                border.width: 1.2
                Text { anchors.centerIn: parent; text: "☾"; color: "#1D1D1F"; font.pixelSize: 16 }
                MouseArea {
                    id: sleepMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: sddm.suspend()
                }
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: "Ruhezustand"
                color: "#F8FAFC"
                font.family: "Inter"
                font.pixelSize: 11.5
                font.weight: Font.Medium
            }
        }

        // Restart
        Column {
            spacing: 6
            Rectangle {
                width: 40; height: 40; radius: 20
                anchors.horizontalCenter: parent.horizontalCenter
                color: rebootMouse.containsMouse ? "#F0FFFFFF" : "#C8F8FAFD"
                border.color: "#B8FFFFFF"
                border.width: 1.2
                Text { anchors.centerIn: parent; text: "↻"; color: "#1D1D1F"; font.pixelSize: 17 }
                MouseArea {
                    id: rebootMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: sddm.reboot()
                }
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: "Neustart"
                color: "#F8FAFC"
                font.family: "Inter"
                font.pixelSize: 11.5
                font.weight: Font.Medium
            }
        }

        // Shutdown
        Column {
            spacing: 6
            Rectangle {
                width: 40; height: 40; radius: 20
                anchors.horizontalCenter: parent.horizontalCenter
                color: powerMouse.containsMouse ? "#F0FFFFFF" : "#C8F8FAFD"
                border.color: "#B8FFFFFF"
                border.width: 1.2
                Text { anchors.centerIn: parent; text: "⏻"; color: "#1D1D1F"; font.pixelSize: 16 }
                MouseArea {
                    id: powerMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: sddm.powerOff()
                }
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: "Ausschalten"
                color: "#F8FAFC"
                font.family: "Inter"
                font.pixelSize: 11.5
                font.weight: Font.Medium
            }
        }
    }

    Component.onCompleted: {
        passwordInput.forceActiveFocus();
    }
}
