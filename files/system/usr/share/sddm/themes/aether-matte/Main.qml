import QtQuick 2.15
import SddmComponents 2.0

Rectangle {
    id: root
    width: 1920
    height: 1080
    color: "#E9EDF3"

    Image {
        anchors.fill: parent
        source: "background.png"
        fillMode: Image.PreserveAspectCrop
        smooth: true
    }

    // Subtle matte veil for calm legibility
    Rectangle {
        anchors.fill: parent
        color: "#18FFFFFF"
    }

    property string currentUser: userModel.lastUser !== "" ? userModel.lastUser : "sam"
    property int sessionIndex: sessionModel.lastIndex >= 0 ? sessionModel.lastIndex : 0
    property string errorText: ""

    Timer {
        interval: 1000
        running: true
        repeat: true
        triggeredOnStart: true
        onTriggered: {
            var now = new Date();
            clockLabel.text = Qt.formatTime(now, "HH:mm");
            dateLabel.text = Qt.formatDate(now, "dddd, d. MMMM");
        }
    }

    Connections {
        target: sddm
        function onLoginFailed() {
            errorText = "Falsches Kennwort";
            passwordInput.text = "";
            passwordInput.forceActiveFocus();
        }
        function onLoginSucceeded() {
            errorText = "";
        }
    }

    // Understated top-center thin clock & calm date
    Column {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.top: parent.top
        anchors.topMargin: Math.round(parent.height * 0.14)
        spacing: 6

        Text {
            id: clockLabel
            anchors.horizontalCenter: parent.horizontalCenter
            text: "20:00"
            color: "#181C24"
            font.family: "Inter"
            font.pixelSize: 82
            font.weight: Font.Light
            renderType: Text.NativeRendering
        }

        Text {
            id: dateLabel
            anchors.horizontalCenter: parent.horizontalCenter
            text: ""
            color: "#475569"
            font.family: "Inter"
            font.pixelSize: 16
            font.weight: Font.Normal
        }
    }

    // Center minimalist user badge & single frosted Kennwort pill
    Column {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.verticalCenter: parent.verticalCenter
        anchors.verticalCenterOffset: 68
        spacing: 14

        Rectangle {
            width: 64
            height: 64
            radius: 32
            anchors.horizontalCenter: parent.horizontalCenter
            color: "#D8FFFFFF"
            border.color: "#22181C24"
            border.width: 1

            Text {
                anchors.centerIn: parent
                text: currentUser.length > 0 ? currentUser.charAt(0).toUpperCase() : "A"
                color: "#181C24"
                font.family: "Inter"
                font.pixelSize: 24
                font.weight: Font.Medium
            }
        }

        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: currentUser
            color: "#181C24"
            font.family: "Inter"
            font.pixelSize: 15
            font.weight: Font.Medium
        }

        Rectangle {
            id: passPill
            width: 280
            height: 44
            radius: 22
            anchors.horizontalCenter: parent.horizontalCenter
            color: "#CCFFFFFF"
            border.color: passwordInput.activeFocus ? "#662563EB" : "#26181C24"
            border.width: 1

            TextInput {
                id: passwordInput
                anchors.left: parent.left
                anchors.leftMargin: 18
                anchors.right: submitBtn.left
                anchors.rightMargin: 8
                anchors.verticalCenter: parent.verticalCenter
                echoMode: TextInput.Password
                color: "#181C24"
                font.family: "Inter"
                font.pixelSize: 14
                focus: true
                clip: true

                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: "Kennwort"
                    color: "#64748B"
                    font.family: "Inter"
                    font.pixelSize: 13.5
                    visible: passwordInput.text.length === 0
                }

                Keys.onReturnPressed: sddm.login(currentUser, passwordInput.text, sessionIndex)
                Keys.onEnterPressed: sddm.login(currentUser, passwordInput.text, sessionIndex)
            }

            Rectangle {
                id: submitBtn
                width: 30
                height: 30
                radius: 15
                anchors.right: parent.right
                anchors.rightMargin: 7
                anchors.verticalCenter: parent.verticalCenter
                color: submitMouse.containsMouse ? "#2563EB" : "#181C24"

                Text {
                    anchors.centerIn: parent
                    text: "→"
                    color: "#FFFFFF"
                    font.pixelSize: 14
                    font.weight: Font.Medium
                }

                MouseArea {
                    id: submitMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: sddm.login(currentUser, passwordInput.text, sessionIndex)
                }
            }
        }

        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: errorText
            color: "#DC2626"
            font.family: "Inter"
            font.pixelSize: 12.5
            visible: errorText.length > 0
        }
    }

    // Tiny subtle power controls bottom-right
    Row {
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.rightMargin: 28
        anchors.bottomMargin: 24
        spacing: 10

        Rectangle {
            width: 34
            height: 34
            radius: 17
            color: sleepMouse.containsMouse ? "#E6FFFFFF" : "#A8FFFFFF"
            border.color: "#20181C24"
            border.width: 1
            Text { anchors.centerIn: parent; text: "☾"; color: "#181C24"; font.pixelSize: 14 }
            MouseArea {
                id: sleepMouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: sddm.suspend()
            }
        }

        Rectangle {
            width: 34
            height: 34
            radius: 17
            color: rebootMouse.containsMouse ? "#E6FFFFFF" : "#A8FFFFFF"
            border.color: "#20181C24"
            border.width: 1
            Text { anchors.centerIn: parent; text: "↻"; color: "#181C24"; font.pixelSize: 15 }
            MouseArea {
                id: rebootMouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: sddm.reboot()
            }
        }

        Rectangle {
            width: 34
            height: 34
            radius: 17
            color: powerMouse.containsMouse ? "#E6FFFFFF" : "#A8FFFFFF"
            border.color: "#20181C24"
            border.width: 1
            Text { anchors.centerIn: parent; text: "⏻"; color: "#181C24"; font.pixelSize: 14 }
            MouseArea {
                id: powerMouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: sddm.powerOff()
            }
        }
    }

    Component.onCompleted: {
        passwordInput.forceActiveFocus();
    }
}
