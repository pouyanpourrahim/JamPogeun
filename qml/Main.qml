import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import QtQuick.Window 2.15

ApplicationWindow {
    id: root
    visible: true
    width: 1510
    height: 940
    minimumWidth: 1080
    minimumHeight: 700
    title: "JamPogeun | نسخه " + APP_VERSION + " | سامانه پیگیری و هماهنگی کالا"
    color: "#f3f6f5"
    font.family: "Segoe UI"
    font.pixelSize: 15

    property string drawerMode: ""
    property bool newCubeDialogOpen: false
    property string noticeText: ""
    property string loginError: ""

    function statusColor(status) {
        if (status === "rejected") return "#ed1c2b"
        if (status === "approved1") return "#afe51b"
        if (status === "approved2") return "#14877e"
        return "#ffe45c"
    }

    function statusTextColor(status) {
        return status === "approved2" || status === "rejected" ? "#ffffff" : "#17201f"
    }

    function createCube() {
        if (newCubeName.text.trim().length === 0) {
            noticeText = "نام مکعب را وارد کنید."
            noticeTimer.restart()
            return
        }
        if (appController.createConversation(newCubeName.text)) {
            newCubeName.clear()
            newCubeDialog.close()
            chatOverlay.visible = true
        }
    }

    Rectangle {
        id: topBar
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        height: 62
        color: "#116f68"
        z: 2

        Column {
            anchors.left: parent.left
            anchors.leftMargin: 24
            anchors.verticalCenter: parent.verticalCenter
            spacing: 1
            Text {
                text: "JamPogeun"
                color: "white"
                font.pixelSize: 22
                font.weight: Font.DemiBold
            }
            Text {
                text: "سامانه پیگیری و هماهنگی کالا · نسخه " + APP_VERSION
                color: "#c9e2de"
                font.pixelSize: 10
            }
        }

        Row {
            anchors.right: parent.right
            anchors.rightMargin: 18
            anchors.verticalCenter: parent.verticalCenter
            layoutDirection: Qt.RightToLeft
            spacing: 10
            Rectangle {
                width: 34; height: 34; radius: 17
                color: "#e3f1ee"
                Text {
                    anchors.centerIn: parent
                    text: appController.username.length > 0 ? appController.username.substring(0, 1).toUpperCase() : "؟"
                    color: "#116f68"
                    font.pixelSize: 16
                    font.bold: true
                }
            }
            Column {
                anchors.verticalCenter: parent.verticalCenter
                spacing: 1
                Text { text: "کاربر فعال"; color: "#c9e2de"; font.pixelSize: 10; horizontalAlignment: Text.AlignRight; width: 160 }
                Text {
                    text: appController.username
                    color: "white"
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                    horizontalAlignment: Text.AlignRight
                    width: 160
                    elide: Text.ElideRight
                }
            }
            Button {
                text: "تغییر کاربر"
                height: 34
                onClicked: {
                    chatOverlay.visible = false
                    approvalDialog.visible = false
                    appController.logout()
                }
                background: Rectangle { radius: 7; color: "#0d625c"; border.color: "#438d86"; border.width: 1 }
                contentItem: Text { text: parent.text; color: "white"; font.pixelSize: 11; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
            }
        }
    }

    // Main canvas
    Item {
        id: mainCanvas
        anchors.top: topBar.bottom
        anchors.left: parent.left
        // When the teal right panel opens, the main canvas relinquishes its
        // width instead of remaining underneath the panel.
        anchors.right: rightDrawer.visible ? rightDrawer.left : sideRail.left
        anchors.bottom: parent.bottom
        clip: true
        Behavior on width { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }

        Rectangle { anchors.fill: parent; color: "#f5f8f7"; z: -1 }

        RowLayout {
            anchors.top: parent.top
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.leftMargin: 30
            anchors.rightMargin: 30
            anchors.topMargin: 22
            height: 56
            layoutDirection: Qt.RightToLeft
            spacing: 14
            Column {
                Layout.fillWidth: true
                spacing: 3
                Text { text: "مدیریت مکعب‌ها"; width: parent.width; horizontalAlignment: Text.AlignRight; color: "#233a36"; font.pixelSize: 21; font.weight: Font.DemiBold }
                Text { text: "درخواست‌ها، وضعیت‌ها و گفت‌وگوهای ثبت‌شده"; width: parent.width; horizontalAlignment: Text.AlignRight; color: "#788985"; font.pixelSize: 12 }
            }
            Rectangle {
                visible: appController.filterLabel !== ""
                width: 1
                height: 36
                color: "#dce6e3"
                Layout.alignment: Qt.AlignVCenter
            }
            Column {
                visible: appController.filterLabel !== ""
                Layout.alignment: Qt.AlignVCenter
                spacing: 2
                Text { text: "تاریخ انتخاب‌شده"; color: "#84928f"; font.pixelSize: 10 }
                Text { text: appController.filterLabel; color: "#315d56"; font.pixelSize: 13; font.weight: Font.Medium }
            }
        }

        // A scrollable card area lets the main page reflow when the right
        // calendar/history drawer takes part of the window width.
        Flickable {
            id: cardsScroller
            anchors.top: parent.top
            anchors.topMargin: 104
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            anchors.leftMargin: 30
            anchors.rightMargin: 30
            clip: true
            contentWidth: width
            contentHeight: cardsFlow.height + 20
            boundsBehavior: Flickable.StopAtBounds

            Flow {
                id: cardsFlow
                x: 0
                y: 0
                width: cardsScroller.width
                height: implicitHeight
                spacing: 22
                flow: Flow.LeftToRight
                layoutDirection: Qt.RightToLeft

                Repeater {
                    model: appController.conversationModel
                    delegate: Rectangle {
                        width: 190
                        height: 218
                        radius: 17
                        color: root.statusColor(model.status)
                        border.width: model.status === "approved2" ? 1 : 0
                        border.color: "#0e6f68"
    
                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                if (appController.openConversation(model.id)) {
                                    chatOverlay.visible = true
                                }
                            }
                        }
                        Column {
                            anchors.fill: parent
                            anchors.margins: 17
                            spacing: 10
                            Text {
                                text: model.title
                                width: parent.width
                                horizontalAlignment: Text.AlignRight
                                color: root.statusTextColor(model.status)
                                font.pixelSize: 18
                                font.weight: Font.DemiBold
                                wrapMode: Text.WordWrap
                            }
                            Text {
                                visible: model.status === "rejected" && model.reason !== ""
                                text: "علت: " + model.reason
                                width: parent.width
                                horizontalAlignment: Text.AlignRight
                                color: root.statusTextColor(model.status)
                                font.pixelSize: 13
                                wrapMode: Text.WordWrap
                                maximumLineCount: 3
                            }
                            Text {
                                visible: model.status === "approved1" || model.status === "approved2"
                                text: "تعداد: " + model.quantity
                                width: parent.width
                                horizontalAlignment: Text.AlignRight
                                color: root.statusTextColor(model.status)
                                font.pixelSize: 14
                                wrapMode: Text.WordWrap
                            }
                            Text {
                                visible: model.status === "approved1" || model.status === "approved2"
                                text: "منبع: " + model.source
                                width: parent.width
                                horizontalAlignment: Text.AlignRight
                                color: root.statusTextColor(model.status)
                                font.pixelSize: 13
                                wrapMode: Text.WordWrap
                            }
                            Item { width: 1; height: 1 }
                            Item { width: 1; height: 3 }
                            Rectangle { width: parent.width; height: 1; color: root.statusTextColor(model.status); opacity: 0.18 }
                            Text {
                                width: parent.width
                                text: model.statusLabel
                                color: root.statusTextColor(model.status)
                                opacity: 0.90
                                font.pixelSize: 11
                                font.weight: Font.DemiBold
                                horizontalAlignment: Text.AlignRight
                            }
                            Text {
                                width: parent.width
                                text: "آخرین اقدام: " + model.updatedBy
                                color: root.statusTextColor(model.status)
                                opacity: 0.76
                                font.pixelSize: 10
                                horizontalAlignment: Text.AlignRight
                                elide: Text.ElideRight
                            }
                        }
                    }
                }
            }
        }

        // Empty state
        Column {
            anchors.centerIn: parent
            visible: appController.conversationCount === 0
            spacing: 9
            Text { text: "مکعبی برای این روز ثبت نشده است"; color: "#82908d"; font.pixelSize: 20; anchors.horizontalCenter: parent.horizontalCenter }
            Text { text: "برای ساخت مورد جدید از دکمه + استفاده کنید"; color: "#9aa5a2"; font.pixelSize: 13; anchors.horizontalCenter: parent.horizontalCenter }
        }

        // Add button
        Rectangle {
            width: 72
            height: 72
            radius: 36
            color: "#16877e"
            anchors.left: parent.left
            anchors.bottom: parent.bottom
            anchors.leftMargin: 32
            anchors.bottomMargin: 32
            Text { anchors.centerIn: parent; text: "+"; color: "white"; font.pixelSize: 62; font.weight: Font.Light; y: -4 }
            MouseArea {
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                onClicked: newCubeDialog.open()
            }
        }
    }

    // Right-side icon rail
    Rectangle {
        id: sideRail
        width: 44
        anchors.top: topBar.bottom
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        color: "#11776f"
        z: 4

        Rectangle {
            width: 44; height: 48; color: drawerMode === "calendar" ? "#0d625c" : "transparent"
            anchors.top: parent.top
            anchors.topMargin: 5
            Image { source: "../assets/calendar.svg"; width: 23; height: 23; anchors.centerIn: parent }
            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: drawerMode = drawerMode === "calendar" ? "" : "calendar" }
        }
        Rectangle {
            width: 44; height: 48; color: drawerMode === "history" ? "#0d625c" : "transparent"
            anchors.top: parent.top
            anchors.topMargin: 54
            Image { source: "../assets/paper.svg"; width: 23; height: 25; anchors.centerIn: parent }
            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: drawerMode = drawerMode === "history" ? "" : "history" }
        }
    }

    // Expandable teal calendar/history panel
    Rectangle {
        id: rightDrawer
        visible: drawerMode !== ""
        z: 3
        width: 350
        anchors.top: topBar.bottom
        anchors.bottom: parent.bottom
        anchors.right: sideRail.left
        color: "#11776f"
        opacity: 1

        Behavior on width { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }

        Column {
            anchors.fill: parent
            anchors.margins: 15
            spacing: 12
            visible: drawerMode === "calendar"

            Row {
                width: parent.width
                height: 36
                layoutDirection: Qt.RightToLeft
                Text { text: "تقویم"; color: "white"; font.pixelSize: 20; verticalAlignment: Text.AlignVCenter; Layout.fillWidth: true }
                Button {
                    text: "›"
                    width: 34; height: 32
                    onClicked: appController.changeMonth(1)
                    background: Rectangle { color: "#0e675f"; radius: 7 }
                    contentItem: Text { text: parent.text; color: "white"; font.pixelSize: 21; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                }
                Text { text: appController.calendarTitle; color: "white"; font.pixelSize: 16; width: 128; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                Button {
                    text: "‹"
                    width: 34; height: 32
                    onClicked: appController.changeMonth(-1)
                    background: Rectangle { color: "#0e675f"; radius: 7 }
                    contentItem: Text { text: parent.text; color: "white"; font.pixelSize: 21; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                }
            }

            Rectangle {
                width: parent.width
                height: 312
                radius: 10
                color: "#ffffff"
                Column {
                    anchors.fill: parent
                    anchors.margins: 8
                    spacing: 3
                    Row {
                        width: parent.width; height: 28
                        layoutDirection: Qt.RightToLeft
                        Repeater {
                            model: ["ش", "ی", "د", "س", "چ", "پ", "ج"]
                            delegate: Text { width: parent.width / 7; height: 28; text: modelData; color: "#687774"; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12 }
                        }
                    }
                    GridLayout {
                        width: parent.width
                        height: 252
                        columns: 7
                        rowSpacing: 2
                        columnSpacing: 2
                        Repeater {
                            model: appController.calendarDays
                            delegate: Rectangle {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                radius: 7
                                color: modelData.selected ? "#16877e" : (modelData.isToday ? "#e0f1ee" : "transparent")
                                border.width: modelData.hasItems ? 1 : 0
                                border.color: "#16877e"
                                opacity: modelData.inMonth ? 1 : 0.30
                                Text {
                                    anchors.centerIn: parent
                                    text: modelData.day
                                    color: modelData.selected ? "white" : "#253331"
                                    font.pixelSize: 12
                                }
                                Rectangle {
                                    width: 4; height: 4; radius: 2
                                    color: modelData.selected ? "white" : "#16877e"
                                    anchors.horizontalCenter: parent.horizontalCenter
                                    anchors.bottom: parent.bottom
                                    anchors.bottomMargin: 3
                                    visible: modelData.hasItems
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    enabled: modelData.inMonth
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: appController.selectCalendarDate(modelData.date)
                                }
                            }
                        }
                    }
                }
            }

            Text {
                text: "روز انتخاب‌شده: " + appController.selectedDateLabel
                color: "white"
                font.pixelSize: 13
                width: parent.width
                horizontalAlignment: Text.AlignRight
            }

            Rectangle { width: parent.width; height: 1; color: "#0b5f59" }
            Rectangle {
                width: parent.width
                height: 42
                radius: 7
                color: "#0d665f"
                Row {
                    anchors.fill: parent
                    anchors.margins: 8
                    layoutDirection: Qt.RightToLeft
                    Text { text: "۱۴ روز گذشته"; color: "white"; font.pixelSize: 15; verticalAlignment: Text.AlignVCenter; Layout.fillWidth: true }
                    Text { text: "⌄"; color: "white"; font.pixelSize: 22; verticalAlignment: Text.AlignVCenter }
                }
                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: drawerMode = "history" }
            }
        }

        Column {
            anchors.fill: parent
            anchors.margins: 15
            spacing: 10
            visible: drawerMode === "history"
            Row {
                width: parent.width; height: 36; layoutDirection: Qt.RightToLeft
                Text { text: "تاریخچه دو هفته اخیر"; color: "white"; font.pixelSize: 20; verticalAlignment: Text.AlignVCenter; Layout.fillWidth: true }
                Button {
                    text: "بازگشت"
                    onClicked: drawerMode = "calendar"
                    background: Rectangle {
                        color: "#0e675f"
                        radius: 7
                    }
                    contentItem: Text {
                        text: parent.text
                        color: "white"
                        font.pixelSize: 12
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }
                }
            }
            Rectangle { width: parent.width; height: 1; color: "#0b5f59" }
            ListView {
                id: twoWeekHistory
                width: parent.width
                height: parent.height - 55
                clip: true
                spacing: 5
                model: appController.historyModelProperty
                ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                delegate: Item {
                    width: ListView.view.width
                    height: model.rowType === "week" ? 43
                          : model.rowType === "day" ? 34
                          : model.rowType === "cube" ? 31 : 25

                    Rectangle {
                        anchors.fill: parent
                        visible: model.rowType === "week"
                        radius: 7
                        color: "#0d625c"
                        Text {
                            anchors.fill: parent
                            anchors.leftMargin: 10
                            anchors.rightMargin: 10
                            text: model.label
                            color: "white"
                            font.pixelSize: 13
                            font.weight: Font.DemiBold
                            horizontalAlignment: Text.AlignRight
                            verticalAlignment: Text.AlignVCenter
                            elide: Text.ElideRight
                        }
                    }
                    Rectangle {
                        anchors.fill: parent
                        anchors.leftMargin: 4
                        anchors.rightMargin: 4
                        anchors.topMargin: 3
                        anchors.bottomMargin: 3
                        visible: model.rowType === "day"
                        radius: 5
                        color: "#23877e"
                        Text {
                            anchors.fill: parent
                            anchors.leftMargin: 9
                            anchors.rightMargin: 9
                            text: model.label
                            color: "white"
                            font.pixelSize: 12
                            font.weight: Font.DemiBold
                            horizontalAlignment: Text.AlignRight
                            verticalAlignment: Text.AlignVCenter
                        }
                    }
                    Text {
                        visible: model.rowType === "cube"
                        anchors.fill: parent
                        anchors.rightMargin: 13
                        text: "•  " + model.title
                        color: "#f3fbf9"
                        font.pixelSize: 13
                        horizontalAlignment: Text.AlignRight
                        verticalAlignment: Text.AlignVCenter
                        elide: Text.ElideRight
                    }
                    Text {
                        visible: model.rowType === "empty"
                        anchors.fill: parent
                        anchors.rightMargin: 15
                        text: model.label
                        color: "#c4d9d5"
                        font.pixelSize: 11
                        font.italic: true
                        horizontalAlignment: Text.AlignRight
                        verticalAlignment: Text.AlignVCenter
                    }
                    Rectangle {
                        visible: model.rowType === "cube"
                        anchors.bottom: parent.bottom
                        anchors.right: parent.right
                        width: parent.width - 18
                        height: 1
                        color: "#0b5f59"
                    }
                    MouseArea {
                        anchors.fill: parent
                        enabled: model.rowType === "day" || model.rowType === "cube"
                        cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                        onClicked: {
                            appController.openHistoryItem(model.date)
                            drawerMode = "calendar"
                        }
                    }
                }
            }
        }
    }

    // Dimmed background and chat window
    Item {
        id: chatOverlay
        anchors.fill: parent
        visible: false
        z: 10

        Rectangle { anchors.fill: parent; color: "#99000000" }

        Rectangle {
            id: chatWindow
            width: Math.min(parent.width - 100, 1180)
            height: Math.min(parent.height - 150, 625)
            anchors.centerIn: parent
            color: "#ffffff"
            radius: 12
            border.width: 1
            border.color: "#b8d4ce"

            Rectangle {
                id: chatHeader
                anchors.top: parent.top
                anchors.left: parent.left
                anchors.right: parent.right
                height: 68
                color: "#116f68"
                Text {
                    text: appController.currentTitle
                    anchors.right: parent.right
                    anchors.rightMargin: 28
                    anchors.verticalCenter: parent.verticalCenter
                    color: "#ffffff"
                    font.pixelSize: 22
                    font.weight: Font.DemiBold
                }
                Text {
                    text: appController.currentStatusLabel
                    anchors.left: parent.left
                    anchors.leftMargin: 68
                    anchors.verticalCenter: parent.verticalCenter
                    color: "#e1f2ef"
                    font.pixelSize: 14
                }
                Text {
                    text: "×"
                    anchors.right: parent.right
                    anchors.rightMargin: 8
                    anchors.top: parent.top
                    color: "white"
                    font.pixelSize: 27
                    visible: false
                }
                Button {
                    text: "×"
                    width: 42; height: 42
                    anchors.left: parent.left
                    anchors.leftMargin: 12
                    anchors.verticalCenter: parent.verticalCenter
                    onClicked: chatOverlay.visible = false
                    background: Rectangle { color: "#0f746b"; radius: 21 }
                    contentItem: Text { text: parent.text; color: "white"; font.pixelSize: 28; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                }
            }

            Row {
                anchors.top: chatHeader.bottom
                anchors.left: parent.left
                anchors.right: parent.right
                height: 42
                visible: appController.currentQuantity !== "" || appController.currentReason !== ""
                layoutDirection: Qt.RightToLeft
                spacing: 18
                Text { visible: appController.currentQuantity !== ""; text: "تعداد: " + appController.currentQuantity; color: "#43716b"; font.pixelSize: 12 }
                Text { visible: appController.currentSource !== ""; text: "منبع: " + appController.currentSource; color: "#43716b"; font.pixelSize: 12 }
                Text { visible: appController.currentReason !== ""; text: "علت مخالفت: " + appController.currentReason; color: "#c51e2a"; font.pixelSize: 12; elide: Text.ElideRight }
            }

            ListView {
                id: messageList
                anchors.top: chatHeader.bottom
                anchors.topMargin: (appController.currentQuantity !== "" || appController.currentReason !== "") ? 42 : 0
                anchors.bottom: bottomBar.top
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.margins: 14
                clip: true
                spacing: 13
                model: appController.messageModel
                onCountChanged: Qt.callLater(function() { positionViewAtEnd() })
                delegate: Item {
                    width: ListView.view.width
                    height: messageColumn.implicitHeight + 12
                    Item {
                        anchors.fill: parent
                        Column {
                            id: messageColumn
                            anchors.right: model.isMine ? parent.right : undefined
                            anchors.left: model.isMine ? undefined : parent.left
                            width: Math.min(Math.max(messageText.implicitWidth + 30, 150), ListView.view.width * 0.68)
                            spacing: 4
                            Text {
                                width: parent.width
                                text: model.sender + "  ·  " + model.time
                                color: "#82918d"
                                font.pixelSize: 10
                                horizontalAlignment: model.isMine ? Text.AlignRight : Text.AlignLeft
                                elide: Text.ElideRight
                            }
                            Rectangle {
                                width: parent.width
                                height: messageText.implicitHeight + 26
                                radius: 11
                                color: model.isMine ? "#e1f1ed" : "#f0f3f2"
                                border.width: 1
                                border.color: model.isMine ? "#c7e3dc" : "#e3e9e7"
                                Text {
                                    id: messageText
                                    anchors.fill: parent
                                    anchors.margins: 13
                                    text: model.text
                                    color: "#21302e"
                                    font.pixelSize: 13
                                    wrapMode: Text.WordWrap
                                    horizontalAlignment: Text.AlignRight
                                }
                            }
                        }
                    }
                }
            }

            Rectangle {
                id: bottomBar
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom
                height: 88
                color: "#ffffff"
                border.color: "#e8eeec"
                border.width: 1

                Rectangle {
                    id: decisionButton
                    width: 74; height: 74; radius: 37
                    anchors.left: parent.left
                    anchors.leftMargin: 18
                    anchors.verticalCenter: parent.verticalCenter
                    color: appController.currentIsClosed ? "#aeb8b5" : "#16877e"
                    Text { anchors.centerIn: parent; text: "✓  ×"; color: "white"; font.pixelSize: 23; font.bold: true }
                    MouseArea {
                        anchors.fill: parent
                        enabled: !appController.currentIsClosed
                        cursorShape: Qt.PointingHandCursor
                        onClicked: approvalDialog.openDialog()
                    }
                }

                TextField {
                    id: messageInput
                    anchors.left: decisionButton.right
                    anchors.leftMargin: 18
                    anchors.right: sendButton.left
                    anchors.rightMargin: 12
                    anchors.verticalCenter: parent.verticalCenter
                    height: 48
                    enabled: !appController.currentIsClosed
                    placeholderText: appController.currentIsClosed ? "این گفت‌وگو نهایی شده است" : "پیام خود را بنویسید..."
                    horizontalAlignment: Text.AlignRight
                    font.pixelSize: 14
                    color: "#172b27"
                    selectionColor: "#16877e"
                    selectedTextColor: "#ffffff"
                    placeholderTextColor: "#84928f"
                    selectByMouse: true
                    background: Rectangle { color: "white"; border.width: 2; border.color: "#16877e"; radius: 9 }
                    onAccepted: sendMessage()
                }

                Rectangle {
                    id: sendButton
                    width: 58; height: 58; radius: 29
                    anchors.right: parent.right
                    anchors.rightMargin: 18
                    anchors.verticalCenter: parent.verticalCenter
                    color: appController.currentIsClosed ? "#b7c1be" : "#16877e"
                    Text { anchors.centerIn: parent; text: "➤"; rotation: -45; color: "white"; font.pixelSize: 25 }
                    MouseArea {
                        anchors.fill: parent
                        enabled: !appController.currentIsClosed
                        cursorShape: Qt.PointingHandCursor
                        onClicked: sendMessage()
                    }
                }
                function sendMessage() {
                    if (messageInput.text.trim().length > 0) {
                        if (appController.sendMessage(messageInput.text)) {
                            messageInput.clear()
                        }
                    }
                }
            }
        }
    }

    // Approval / rejection mini-window
    Item {
        id: approvalDialog
        anchors.fill: parent
        visible: false
        z: 30
        property string choice: "approve"

        function openDialog() {
            choice = "approve"
            quantityField.text = appController.currentQuantity
            sourceField.text = appController.currentSource
            reasonField.text = appController.currentReason
            visible = true
            if (choice === "approve") {
                quantityField.forceActiveFocus()
            } else {
                reasonField.forceActiveFocus()
            }
        }
        Rectangle { anchors.fill: parent; color: "#78000000" }
        Rectangle {
            width: 490
            height: choice === "approve" ? 365 : 325
            anchors.centerIn: parent
            color: "#ffffff"
            radius: 8
            border.width: 1
            border.color: "#b8d4ce"

            Row {
                anchors.top: parent.top
                anchors.left: parent.left
                anchors.right: parent.right
                height: 66
                Rectangle {
                    width: parent.width / 2; height: parent.height
                    color: approvalDialog.choice === "approve" ? "#16877e" : "#e3eeeb"
                    Text { anchors.centerIn: parent; text: "تأیید"; color: approvalDialog.choice === "approve" ? "white" : "#31514c"; font.pixelSize: 20 }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: approvalDialog.choice = "approve" }
                }
                Rectangle {
                    width: 2; height: parent.height; color: "#225f59"
                }
                Rectangle {
                    width: parent.width / 2 - 2; height: parent.height
                    color: approvalDialog.choice === "reject" ? "#ed1c2b" : "#f5e4e5"
                    Text { anchors.centerIn: parent; text: "مخالفت"; color: approvalDialog.choice === "reject" ? "white" : "#96323a"; font.pixelSize: 20 }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: approvalDialog.choice = "reject" }
                }
            }

            Column {
                anchors.top: parent.top
                anchors.topMargin: 90
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.margins: 28
                spacing: 13
                visible: approvalDialog.choice === "approve"
                Text { text: appController.currentStatus === "approved1" ? "ثبت تأیید نهایی" : "اطلاعات تأیید"; color: "#28534d"; font.pixelSize: 14; width: parent.width; horizontalAlignment: Text.AlignRight }
                TextField {
                    id: quantityField
                    width: parent.width
                    height: 43
                    placeholderText: "تعداد"
                    placeholderTextColor: "#84928f"
                    color: "#172b27"
                    selectionColor: "#16877e"
                    selectedTextColor: "#ffffff"
                    horizontalAlignment: Text.AlignRight
                    selectByMouse: true
                    background: Rectangle { radius: 7; border.width: 1; border.color: quantityField.activeFocus ? "#16877e" : "#9bbdb8"; color: "#ffffff" }
                }
                TextField {
                    id: sourceField
                    width: parent.width
                    height: 43
                    placeholderText: "منبع / فروشگاه"
                    placeholderTextColor: "#84928f"
                    color: "#172b27"
                    selectionColor: "#16877e"
                    selectedTextColor: "#ffffff"
                    horizontalAlignment: Text.AlignRight
                    selectByMouse: true
                    background: Rectangle { radius: 7; border.width: 1; border.color: sourceField.activeFocus ? "#16877e" : "#9bbdb8"; color: "#ffffff" }
                }
            }
            Column {
                anchors.top: parent.top
                anchors.topMargin: 105
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.margins: 28
                spacing: 10
                visible: approvalDialog.choice === "reject"
                Text { text: "علت مخالفت"; color: "#a51d28"; font.pixelSize: 15; width: parent.width; horizontalAlignment: Text.AlignRight }
                TextArea {
                    id: reasonField
                    width: parent.width
                    height: 105
                    placeholderText: "علت مخالفت را بنویسید..."
                    placeholderTextColor: "#9b8587"
                    color: "#172b27"
                    selectionColor: "#ed1c2b"
                    selectedTextColor: "#ffffff"
                    horizontalAlignment: Text.AlignRight
                    wrapMode: TextArea.Wrap
                    selectByMouse: true
                    background: Rectangle { radius: 7; border.width: 1; border.color: reasonField.activeFocus ? "#ed1c2b" : "#d6a4a8"; color: "#ffffff" }
                }
            }

            Row {
                anchors.bottom: parent.bottom
                anchors.bottomMargin: 17
                anchors.right: parent.right
                anchors.rightMargin: 24
                spacing: 10
                Button {
                    text: "ثبت"
                    width: 100; height: 38
                    onClicked: {
                        if (approvalDialog.choice === "approve" && (quantityField.text.trim().length === 0 || sourceField.text.trim().length === 0)) {
                            noticeText = "لطفاً تعداد و منبع را وارد کنید."
                            noticeTimer.restart()
                        } else if (approvalDialog.choice === "reject" && reasonField.text.trim().length === 0) {
                            noticeText = "لطفاً علت مخالفت را وارد کنید."
                            noticeTimer.restart()
                        } else {
                            if (appController.submitDecision(approvalDialog.choice === "approve", quantityField.text, sourceField.text, reasonField.text)) {
                                approvalDialog.visible = false
                            }
                        }
                    }
                    background: Rectangle { radius: 7; color: approvalDialog.choice === "approve" ? "#16877e" : "#ed1c2b" }
                    contentItem: Text { text: parent.text; color: "white"; font.pixelSize: 14; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                }
                Button {
                    text: "انصراف"
                    width: 90; height: 38
                    onClicked: approvalDialog.visible = false
                    background: Rectangle { radius: 7; color: "#e8eeec" }
                    contentItem: Text { text: parent.text; color: "#31514c"; font.pixelSize: 14; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                }
            }
        }
    }

    // New cube dialog
    Dialog {
        id: newCubeDialog
        modal: true
        x: (root.width - width) / 2
        y: (root.height - height) / 2
        width: 390
        title: "ساخت مکعب جدید"
        standardButtons: Dialog.NoButton
        background: Rectangle { color: "white"; radius: 9; border.width: 2; border.color: "#16877e" }
        contentItem: Item {
            implicitWidth: 350
            implicitHeight: 150
            Column {
                anchors.fill: parent
                anchors.margins: 18
                spacing: 14
                Text { text: "نام کالا / مکعب"; color: "#31514c"; font.pixelSize: 14; width: parent.width; horizontalAlignment: Text.AlignRight }
                TextField {
                    id: newCubeName
                    width: parent.width
                    height: 44
                    placeholderText: "نام را وارد کنید"
                    placeholderTextColor: "#84928f"
                    color: "#172b27"
                    selectionColor: "#16877e"
                    selectedTextColor: "#ffffff"
                    horizontalAlignment: Text.AlignRight
                    selectByMouse: true
                    background: Rectangle { radius: 7; border.width: 1; border.color: newCubeName.activeFocus ? "#16877e" : "#cadbd6"; color: "#ffffff" }
                    onAccepted: root.createCube()
                }
                Row {
                    spacing: 10
                    anchors.right: parent.right
                    Button {
                        text: "ایجاد"
                        onClicked: root.createCube()
                        background: Rectangle {
                            color: "#16877e"
                            radius: 7
                        }
                        contentItem: Text {
                            text: parent.text
                            color: "white"
                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter
                        }
                    }
                    Button { text: "انصراف"; onClicked: newCubeDialog.close() }
                }
            }
        }
    }

    // Small toast / notification
    Rectangle {
        id: notice
        visible: noticeText.length > 0
        z: 50
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 24
        width: Math.min(parent.width - 40, noticeLabel.implicitWidth + 42)
        height: 44
        radius: 9
        color: "#244c47"
        Text { id: noticeLabel; anchors.centerIn: parent; text: noticeText; color: "white"; font.pixelSize: 13 }
        Timer { id: noticeTimer; interval: 2600; onTriggered: noticeText = "" }
    }

    Connections {
        target: appController
        function onNotification(message) {
            if (!appController.isLoggedIn) {
                loginError = message
            } else {
                noticeText = message
                noticeTimer.restart()
            }
        }
    }

    // First screen: each session begins by identifying the active operator.
    Rectangle {
        id: loginScreen
        anchors.fill: parent
        visible: !appController.isLoggedIn
        z: 1000
        color: "#eaf0ee"

        Rectangle {
            anchors.fill: parent
            color: "#0c514b"
            opacity: 0.08
        }

        Rectangle {
            width: 440
            height: 410
            anchors.centerIn: parent
            radius: 16
            color: "white"
            border.width: 1
            border.color: "#d5e3df"

            Column {
                anchors.fill: parent
                anchors.margins: 34
                spacing: 15
                Rectangle {
                    width: 58; height: 58; radius: 15
                    color: "#116f68"
                    anchors.horizontalCenter: parent.horizontalCenter
                    Text { anchors.centerIn: parent; text: "J"; color: "white"; font.pixelSize: 30; font.weight: Font.DemiBold }
                }
                Text {
                    text: "ورود به JamPogeun"
                    width: parent.width
                    horizontalAlignment: Text.AlignHCenter
                    color: "#203a35"
                    font.pixelSize: 23
                    font.weight: Font.DemiBold
                }
                Text {
                    text: "برای ثبت و پیگیری فعالیت‌ها، نام کاربری خود را وارد کنید."
                    width: parent.width
                    horizontalAlignment: Text.AlignHCenter
                    color: "#788985"
                    font.pixelSize: 12
                    wrapMode: Text.WordWrap
                }
                Item { width: 1; height: 4 }
                Text {
                    text: "نام کاربری"
                    width: parent.width
                    horizontalAlignment: Text.AlignRight
                    color: "#405d57"
                    font.pixelSize: 13
                    font.weight: Font.Medium
                }
                // Use a plain TextInput instead of Controls.TextField so the
                // text color is explicit and cannot be overridden by the active Qt style.
                Rectangle {
                    id: loginInputFrame
                    width: parent.width
                    height: 48
                    radius: 8
                    color: "#fbfdfc"
                    border.width: loginField.activeFocus ? 2 : 1
                    border.color: loginField.activeFocus ? "#16877e" : "#cadbd6"

                    Text {
                        anchors.right: parent.right
                        anchors.rightMargin: 13
                        anchors.verticalCenter: parent.verticalCenter
                        text: "مثلاً: Pouyan"
                        color: "#879590"
                        font.pixelSize: 15
                        font.family: "Segoe UI"
                        visible: loginField.text.length === 0
                        z: 0
                    }
                    TextInput {
                        id: loginField
                        anchors.fill: parent
                        anchors.leftMargin: 12
                        anchors.rightMargin: 12
                        text: appController.lastUsername
                        maximumLength: 32
                        color: "#172b27"
                        selectionColor: "#16877e"
                        selectedTextColor: "#ffffff"
                        horizontalAlignment: TextInput.AlignRight
                        verticalAlignment: TextInput.AlignVCenter
                        // TextInput determines bidi direction from entered characters.
                        // Right alignment is set above; TextInput has no textDirection property.
                        font.pixelSize: 16
                        font.family: "Segoe UI"
                        selectByMouse: true
                        focus: true
                        cursorVisible: true
                        z: 1
                        onTextChanged: loginError = ""
                        onAccepted: appController.login(text)
                        Component.onCompleted: {
                            cursorPosition = text.length
                            forceActiveFocus()
                        }
                    }
                }
                Text {
                    width: parent.width
                    height: 18
                    text: loginError
                    visible: loginError.length > 0
                    horizontalAlignment: Text.AlignRight
                    color: "#c33a43"
                    font.pixelSize: 11
                }
                Button {
                    text: "ورود به برنامه"
                    width: parent.width
                    height: 48
                    onClicked: appController.login(loginField.text)
                    background: Rectangle { radius: 8; color: "#116f68" }
                    contentItem: Text { text: parent.text; color: "white"; font.pixelSize: 14; font.weight: Font.DemiBold; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                }
                Text {
                    text: "نام واردشده به‌عنوان شناسه فعالیت‌های این نشست ثبت می‌شود."
                    width: parent.width
                    horizontalAlignment: Text.AlignHCenter
                    color: "#9aa8a4"
                    font.pixelSize: 10
                }
            }
        }
    }
}
