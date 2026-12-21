import QtQuick 2.15

Rectangle {
    id: root
    color: "#0A0A0B"
    property int stage

    Item {
        id: centerGroup
        anchors.centerIn: parent
        width: 260
        height: 280
        opacity: 0

        NumberAnimation on opacity {
            from: 0; to: 1; duration: 350; easing.type: Easing.OutCubic; running: true
        }

        // Outer subtle track ring
        Rectangle {
            id: outerRing
            width: 112; height: 112; radius: 56
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: parent.top
            anchors.topMargin: 28
            color: "transparent"
            border.color: "#26262A"
            border.width: 2

            Canvas {
                id: arcCanvas
                anchors.fill: parent
                property real angle: 0
                onAngleChanged: requestPaint()
                onPaint: {
                    var ctx = getContext("2d");
                    ctx.reset();
                    ctx.lineWidth = 3;
                    ctx.lineCap = "round";
                    ctx.strokeStyle = "#F4F4F5";
                    ctx.beginPath();
                    ctx.arc(width / 2, height / 2, width / 2 - 2, angle, angle + Math.PI * 0.72);
                    ctx.stroke();

                    ctx.lineWidth = 2;
                    ctx.strokeStyle = "#8E8E93";
                    ctx.beginPath();
                    ctx.arc(width / 2, height / 2, width / 2 - 18, -angle * 1.15, -angle * 1.15 + Math.PI * 0.55);
                    ctx.stroke();
                }
                NumberAnimation on angle {
                    from: 0; to: Math.PI * 2; duration: 1800; loops: Animation.Infinite; running: true
                }
            }

            // Center breathing core
            Rectangle {
                width: 16; height: 16; radius: 8
                anchors.centerIn: parent
                color: "#F4F4F5"
                SequentialAnimation on opacity {
                    loops: Animation.Infinite
                    NumberAnimation { from: 0.75; to: 1.0; duration: 900; easing.type: Easing.InOutSine }
                    NumberAnimation { from: 1.0; to: 0.75; duration: 900; easing.type: Easing.InOutSine }
                }
            }
        }

        // Minimal progress bar
        Rectangle {
            id: progressTrack
            width: 140; height: 2; radius: 1
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: outerRing.bottom
            anchors.topMargin: 36
            color: "#1F1F24"

            Rectangle {
                height: parent.height
                radius: 1
                color: "#F4F4F5"
                width: Math.min(parent.width, Math.max(24, (parent.width / 6) * Math.max(1, root.stage)))
                Behavior on width {
                    NumberAnimation { duration: 300; easing.type: Easing.OutCubic }
                }
            }
        }

        // Minimal spaced wordmark
        Text {
            text: "A E T H E R"
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: progressTrack.bottom
            anchors.topMargin: 24
            color: "#E4E4E7"
            font.family: "Inter"
            font.pixelSize: 13
            font.letterSpacing: 4
            font.weight: Font.Light
        }
    }
}
