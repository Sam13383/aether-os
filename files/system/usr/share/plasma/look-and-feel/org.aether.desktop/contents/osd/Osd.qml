import QtQuick
import QtQuick.Layouts
import org.kde.plasma.core as PlasmaCore
import org.kde.kirigami as Kirigami

PlasmaCore.Dialog {
    id: root

    property int timeout: 1800
    property var osdValue
    property int osdMaxValue: 100
    property string osdAdditionalText: ""
    property string icon: ""
    property bool showingProgress: false

    location: PlasmaCore.Types.Floating
    type: PlasmaCore.Dialog.OnScreenDisplay
    outputOnly: true
    backgroundHints: PlasmaCore.Dialog.NoBackground

    mainItem: Item {
        implicitWidth: pill.implicitWidth + 16
        implicitHeight: pill.implicitHeight + 16

        // Subtle outer drop shadow ring
        Rectangle {
            anchors.fill: pill
            anchors.margins: -1
            radius: pill.radius + 1
            color: "transparent"
            border.color: "#140F172A"
            border.width: 1
        }

        // Sleek floating matte-frosted pill (macOS-style)
        Rectangle {
            id: pill
            anchors.centerIn: parent
            implicitWidth: Math.max(236, row.implicitWidth + 32)
            implicitHeight: 54
            radius: 27
            color: "#EBF8FAFD"
            border.color: "#C8FFFFFF"
            border.width: 1.2

            RowLayout {
                id: row
                anchors.fill: parent
                anchors.leftMargin: 16
                anchors.rightMargin: 18
                spacing: 12

                Kirigami.Icon {
                    source: root.icon
                    Layout.preferredWidth: 22
                    Layout.preferredHeight: 22
                    visible: root.icon.length > 0
                    color: "#1D1D1F"
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4

                    RowLayout {
                        Layout.fillWidth: true
                        visible: root.osdAdditionalText.length > 0 || !root.showingProgress

                        Text {
                            text: root.osdAdditionalText.length > 0 ? root.osdAdditionalText : (typeof root.osdValue === "string" ? root.osdValue : "")
                            color: "#1D1D1F"
                            font.family: "Inter"
                            font.pixelSize: 12.5
                            font.weight: Font.Medium
                            elide: Text.ElideRight
                            Layout.fillWidth: true
                        }

                        Text {
                            visible: root.showingProgress && typeof root.osdValue === "number"
                            text: Math.round((Number(root.osdValue) / Math.max(1, root.osdMaxValue)) * 100) + "%"
                            color: "#6E6E73"
                            font.family: "Inter"
                            font.pixelSize: 11.5
                            font.weight: Font.Medium
                        }
                    }

                    // Matte progress bar with #007AFF fill
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10
                        visible: root.showingProgress

                        Rectangle {
                            id: track
                            Layout.fillWidth: true
                            Layout.minimumWidth: 128
                            height: 6
                            radius: 3
                            color: "#1C0F172A"

                            Rectangle {
                                height: parent.height
                                radius: 3
                                color: "#007AFF"
                                width: {
                                    var val = typeof root.osdValue === "number" ? root.osdValue : 0;
                                    var ratio = Math.max(0, Math.min(1, val / Math.max(1, root.osdMaxValue)));
                                    return parent.width * ratio;
                                }
                                Behavior on width {
                                    NumberAnimation { duration: 110; easing.type: Easing.OutCubic }
                                }
                            }
                        }

                        Text {
                            visible: root.osdAdditionalText.length === 0 && typeof root.osdValue === "number"
                            text: Math.round((Number(root.osdValue) / Math.max(1, root.osdMaxValue)) * 100) + "%"
                            color: "#1D1D1F"
                            font.family: "Inter"
                            font.pixelSize: 12
                            font.weight: Font.DemiBold
                            Layout.minimumWidth: 32
                            horizontalAlignment: Text.AlignRight
                        }
                    }
                }
            }
        }
    }
}
