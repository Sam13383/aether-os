import QtQuick

Item {
    id: root
    property int stage

    // Seamless wallpaper continuation from SDDM Login Screen -> Desktop
    Image {
        anchors.fill: parent
        source: "file:///usr/share/wallpapers/AetherMatte/contents/images/3840x2160.png"
        fillMode: Image.PreserveAspectCrop
        smooth: true
    }

    // Airy light matte-frosted atmospheric veil
    Rectangle {
        anchors.fill: parent
        color: "#88F5F8FC"
    }

    // Centered matte-frosted pill card
    Rectangle {
        id: centerCard
        anchors.centerIn: parent
        width: 248
        height: 232
        radius: 28
        color: "#E8FCFDFF"
        border.color: "#160F172A"
        border.width: 1
        opacity: 0
        scale: 0.96

        NumberAnimation on opacity {
            from: 0; to: 1; duration: 320; easing.type: Easing.OutCubic; running: true
        }
        NumberAnimation on scale {
            from: 0.96; to: 1.0; duration: 320; easing.type: Easing.OutCubic; running: true
        }

        // Crisp 1px inner white rim
        Rectangle {
            anchors.fill: parent
            anchors.margins: 1
            radius: 27
            color: "transparent"
            border.color: "#CCFFFFFF"
            border.width: 1
        }

        // Subtle animated ring
        Rectangle {
            id: outerRing
            width: 84; height: 84; radius: 42
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: parent.top
            anchors.topMargin: 34
            color: "transparent"
            border.color: "#180F172A"
            border.width: 2

            Canvas {
                id: arcCanvas
                anchors.fill: parent
                property real angle: 0
                onAngleChanged: requestPaint()
                onPaint: {
                    var ctx = getContext("2d");
                    ctx.reset();
                    ctx.lineWidth = 2.6;
                    ctx.lineCap = "round";
                    ctx.strokeStyle = "#007AFF";
                    ctx.beginPath();
                    ctx.arc(width / 2, height / 2, width / 2 - 2, angle, angle + Math.PI * 0.72);
                    ctx.stroke();

                    ctx.lineWidth = 1.8;
                    ctx.strokeStyle = "#94A3B8";
                    ctx.beginPath();
                    ctx.arc(width / 2, height / 2, width / 2 - 14, -angle * 1.15, -angle * 1.15 + Math.PI * 0.55);
                    ctx.stroke();
                }
                NumberAnimation on angle {
                    from: 0; to: Math.PI * 2; duration: 1600; loops: Animation.Infinite; running: true
                }
            }

            Rectangle {
                width: 12; height: 12; radius: 6
                anchors.centerIn: parent
                color: "#007AFF"
                SequentialAnimation on opacity {
                    loops: Animation.Infinite
                    NumberAnimation { from: 0.45; to: 1.0; duration: 850; easing.type: Easing.InOutSine }
                    NumberAnimation { from: 1.0; to: 0.45; duration: 850; easing.type: Easing.InOutSine }
                }
            }
        }

        // Minimal matte progress bar
        Rectangle {
            id: progressTrack
            width: 132; height: 4; radius: 2
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: outerRing.bottom
            anchors.topMargin: 28
            color: "#160F172A"

            Rectangle {
                height: parent.height
                radius: 2
                color: "#007AFF"
                width: Math.min(parent.width, Math.max(22, (parent.width / 6) * Math.max(1, root.stage)))
                Behavior on width {
                    NumberAnimation { duration: 280; easing.type: Easing.OutCubic }
                }
            }
        }

        // Minimal spaced wordmark
        Text {
            text: "A E T H E R"
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: progressTrack.bottom
            anchors.topMargin: 18
            color: "#1D1D1F"
            font.family: "Inter"
            font.pixelSize: 12.5
            font.letterSpacing: 4
            font.weight: Font.Medium
        }
    }
}
