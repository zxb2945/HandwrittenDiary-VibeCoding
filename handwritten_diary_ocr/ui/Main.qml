import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Dialogs 1.3
import QtQuick.Layouts 1.3

ApplicationWindow {
    id: window
    width: 1180
    height: 760
    visible: true
    title: "HandwrittenDiary OCR"
    color: "#f7f5ef"

    FontLoader {
        id: appFont
        source: ""
    }

    FileDialog {
        id: keyFileDialog
        title: "Select Baidu OCR key file"
        fileMode: FileDialog.OpenFile
        nameFilters: ["Text files (*.txt)", "All files (*)"]
        onAccepted: backend.setKeyFile(selectedFile.toString())
    }

    FolderDialog {
        id: inputFolderDialog
        title: "Select image folder"
        onAccepted: backend.setInputDir(selectedFolder.toString())
    }

    FolderDialog {
        id: outputFolderDialog
        title: "Select output folder"
        onAccepted: backend.setOutputDir(selectedFolder.toString())
    }

    header: ToolBar {
        height: 62
        background: Rectangle {
            color: "#1f2933"
        }

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 18
            anchors.rightMargin: 18
            spacing: 12

            Label {
                text: "HandwrittenDiary OCR"
                color: "#ffffff"
                font.pixelSize: 20
                font.bold: true
                Layout.preferredWidth: 260
            }

            Label {
                text: backend.log
                color: "#d9e2ec"
                elide: Text.ElideRight
                Layout.fillWidth: true
            }

            Button {
                text: backend.running ? "Running" : "Start OCR"
                enabled: !backend.running && backend.images.length > 0
                onClicked: backend.startOcr()
            }

            Button {
                text: "Export MD"
                enabled: !backend.running
                onClicked: backend.exportMarkdown()
            }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 16
        spacing: 12

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 82
            radius: 6
            color: "#ffffff"
            border.color: "#d8dee4"

            GridLayout {
                anchors.fill: parent
                anchors.margins: 12
                columns: 6
                columnSpacing: 8
                rowSpacing: 8

                Label {
                    text: "Images"
                    color: "#334e68"
                    Layout.preferredWidth: 54
                }

                TextField {
                    text: backend.inputDir
                    selectByMouse: true
                    onEditingFinished: backend.setInputDir(text)
                    Layout.fillWidth: true
                }

                Button {
                    text: "Browse"
                    onClicked: inputFolderDialog.open()
                }

                Label {
                    text: "Output"
                    color: "#334e68"
                    Layout.preferredWidth: 54
                }

                TextField {
                    text: backend.outputDir
                    selectByMouse: true
                    onEditingFinished: backend.setOutputDir(text)
                    Layout.fillWidth: true
                }

                Button {
                    text: "Browse"
                    onClicked: outputFolderDialog.open()
                }

                Label {
                    text: "Key"
                    color: "#334e68"
                }

                TextField {
                    text: backend.keyFile
                    selectByMouse: true
                    onEditingFinished: backend.setKeyFile(text)
                    Layout.fillWidth: true
                    Layout.columnSpan: 4
                }

                Button {
                    text: "Browse"
                    onClicked: keyFileDialog.open()
                }
            }
        }

        ProgressBar {
            Layout.fillWidth: true
            from: 0
            to: 1
            value: backend.progress
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 12

            Rectangle {
                Layout.preferredWidth: 270
                Layout.fillHeight: true
                radius: 6
                color: "#ffffff"
                border.color: "#d8dee4"

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 10
                    spacing: 8

                    RowLayout {
                        Layout.fillWidth: true

                        Label {
                            text: "Images"
                            font.bold: true
                            font.pixelSize: 15
                            color: "#243b53"
                            Layout.fillWidth: true
                        }

                        Button {
                            text: "Refresh"
                            enabled: !backend.running
                            onClicked: backend.refreshImages()
                        }
                    }

                    ListView {
                        id: imageList
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        model: backend.images
                        currentIndex: backend.selectedIndex

                        delegate: Rectangle {
                            width: imageList.width
                            height: 62
                            radius: 5
                            color: index === backend.selectedIndex ? "#e6f0ff" : "transparent"
                            border.color: index === backend.selectedIndex ? "#4c7ed9" : "transparent"

                            MouseArea {
                                anchors.fill: parent
                                onClicked: backend.selectImage(index)
                            }

                            Column {
                                anchors.fill: parent
                                anchors.margins: 8
                                spacing: 5

                                Text {
                                    text: modelData.name
                                    color: "#102a43"
                                    font.pixelSize: 14
                                    elide: Text.ElideRight
                                    width: parent.width
                                }

                                Text {
                                    text: modelData.statusLabel
                                    color: modelData.status === "error" ? "#b42318" : "#52606d"
                                    font.pixelSize: 12
                                    width: parent.width
                                    elide: Text.ElideRight
                                }
                            }
                        }
                    }
                }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                radius: 6
                color: "#ffffff"
                border.color: "#d8dee4"

                Image {
                    id: preview
                    anchors.fill: parent
                    anchors.margins: 12
                    source: backend.selectedIndex >= 0 ? backend.images[backend.selectedIndex].url : ""
                    fillMode: Image.PreserveAspectFit
                    cache: false
                }
            }

            Rectangle {
                Layout.preferredWidth: 390
                Layout.fillHeight: true
                radius: 6
                color: "#ffffff"
                border.color: "#d8dee4"

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 10
                    spacing: 8

                    RowLayout {
                        Layout.fillWidth: true

                        Label {
                            text: backend.selectedIndex >= 0 ? backend.images[backend.selectedIndex].name : "OCR Text"
                            font.bold: true
                            color: "#243b53"
                            elide: Text.ElideRight
                            Layout.fillWidth: true
                        }

                        Button {
                            text: "Save"
                            enabled: backend.selectedIndex >= 0
                            onClicked: backend.saveCurrentText(textEdit.text)
                        }
                    }

                    TextArea {
                        id: textEdit
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        text: backend.currentText
                        wrapMode: TextEdit.Wrap
                        selectByMouse: true
                        font.pixelSize: 15
                        color: "#102a43"
                        background: Rectangle {
                            color: "#fbfbfb"
                            border.color: "#d8dee4"
                            radius: 5
                        }

                        Connections {
                            target: backend
                            function onCurrentTextChanged() {
                                textEdit.text = backend.currentText
                            }
                        }
                    }
                }
            }
        }
    }
}
