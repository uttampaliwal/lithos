import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

Rectangle {
    id: root
    width: 1920
    height: 1080
    color: "#1B2733"

    // SDDM exposes theme.conf as a QVariantMap in QML (INI values arrive as
    // strings); there is no boolValue()/stringValue() method on the config
    // object. Parse values defensively so missing keys fall back cleanly.
    function configString(key, fallback) {
        if (!config)
            return fallback;
        var value = config[key];
        if (value === undefined || value === null)
            return fallback;
        var text = String(value);
        return text.length > 0 ? text : fallback;
    }

    function configBool(key, fallback) {
        if (!config)
            return fallback;
        var value = config[key];
        if (value === undefined || value === null)
            return fallback;
        if (value === true)
            return true;
        if (value === false)
            return false;
        var normalized = String(value).trim().toLowerCase();
        if (normalized === "true" || normalized === "1" || normalized === "yes" || normalized === "on")
            return true;
        if (normalized === "false" || normalized === "0" || normalized === "no" || normalized === "off")
            return false;
        return fallback;
    }

    readonly property string backgroundSource: configString("background", "background.png")
    readonly property string logoSource: configString("logo", "logo.png")
    readonly property string logoSmallSource: configString("logoSmall", "logo-small.png")
    readonly property string accentValue: configString("accentColor", "#C65A32")
    readonly property bool showLiveHint: configBool("showLiveHint", false)
    readonly property string subtitleText: configString("subtitle", "LITHOS LINUX")

    // Lithos Riven Crest palette
    readonly property color accent: accentValue
    readonly property color accentSoft: "#F6F0E4"
    readonly property color textPrimary: "#F6F0E4"
    readonly property color textMuted: "#A7B0B7"
    readonly property color panelColor: Qt.rgba(0.078, 0.114, 0.149, 0.88)
    readonly property color fieldColor: Qt.rgba(0.106, 0.153, 0.2, 0.82)
    readonly property color danger: "#E08A6A"

    property bool busy: false
    property date now: new Date()

    function resolveAsset(path, fallback) {
        var value = path && path.length > 0 ? path : fallback;
        if (value.indexOf("file://") === 0 || value.indexOf("qrc:/") === 0)
            return value;
        return Qt.resolvedUrl(value);
    }

    function doLogin() {
        if (busy)
            return;

        var user = userField.text.trim();
        if (user.length === 0) {
            errorMessage.text = "Please enter a username.";
            userField.forceActiveFocus();
            return;
        }

        errorMessage.text = "";
        busy = true;
        var sessionIndex = sessionCombo.currentIndex >= 0 ? sessionCombo.currentIndex : 0;
        sddm.login(user, passwordField.text, sessionIndex);
    }

    Component.onCompleted: {
        now = new Date();
        if (userField.text.length === 0)
            userField.forceActiveFocus();
        else
            passwordField.forceActiveFocus();
    }

    Timer {
        interval: 1000
        running: true
        repeat: true
        onTriggered: root.now = new Date()
    }

    Connections {
        target: sddm

        function onLoginSucceeded() {
            root.busy = false;
            errorMessage.text = "";
        }

        function onLoginFailed() {
            root.busy = false;
            passwordField.text = "";
            errorMessage.text = "Authentication failed. Please try again.";
            passwordField.forceActiveFocus();
        }

        function onInformationMessage(message) {
            root.busy = false;
            errorMessage.text = message;
        }
    }

    // -----------------------------------------------------------------------
    // Background
    // -----------------------------------------------------------------------
    Image {
        id: backgroundImage
        anchors.fill: parent
        source: root.resolveAsset(root.backgroundSource, "background.png")
        fillMode: Image.PreserveAspectCrop
        asynchronous: false
        onStatusChanged: {
            if (status === Image.Error && source !== Qt.resolvedUrl("background.png"))
                source = Qt.resolvedUrl("background.png");
        }
    }

    Rectangle {
        anchors.fill: parent
        color: Qt.rgba(0.106, 0.153, 0.2, 0.32)
    }

    // Subtle vignette-like edges
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: Qt.rgba(0.078, 0.114, 0.149, 0.62) }
            GradientStop { position: 0.28; color: "transparent" }
            GradientStop { position: 0.72; color: "transparent" }
            GradientStop { position: 1.0; color: Qt.rgba(0.078, 0.114, 0.149, 0.78) }
        }
    }

    // -----------------------------------------------------------------------
    // Top bar
    // -----------------------------------------------------------------------
    RowLayout {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.leftMargin: 36
        anchors.rightMargin: 36
        anchors.topMargin: 28
        spacing: 14

        Image {
            // 32 px micro icon: marks below 48 px omit the terracotta seam.
            source: root.resolveAsset(root.logoSmallSource, "logo-small.png")
            Layout.preferredWidth: 32
            Layout.preferredHeight: 32
            Layout.alignment: Qt.AlignVCenter
            fillMode: Image.PreserveAspectFit
            smooth: false
        }

        ColumnLayout {
            spacing: 0
            Text {
                text: "LITHOS"
                color: root.textPrimary
                font.family: "Cascadia Code"
                font.pixelSize: 17
                font.bold: true
                font.letterSpacing: 4
            }
            Text {
                text: root.subtitleText
                color: root.textMuted
                font.family: "Cascadia Code"
                font.pixelSize: 10
                font.letterSpacing: 1.5
            }
        }

        Item { Layout.fillWidth: true }

        ColumnLayout {
            spacing: 0
            Text {
                Layout.alignment: Qt.AlignRight
                text: Qt.formatDateTime(root.now, "HH:mm")
                color: root.accent
                font.family: "Cascadia Code"
                font.pixelSize: 26
                font.bold: true
            }
            Text {
                Layout.alignment: Qt.AlignRight
                text: Qt.formatDateTime(root.now, "ddd, dd MMM yyyy")
                color: root.textMuted
                font.family: "Cascadia Code"
                font.pixelSize: 11
            }
        }
    }

    // -----------------------------------------------------------------------
    // Login card
    // -----------------------------------------------------------------------
    Rectangle {
        id: cardGlow
        anchors.centerIn: parent
        width: card.width + 28
        height: card.height + 28
        color: "transparent"
        border.color: root.accent
        border.width: 1
        radius: 26
        opacity: 0.25

        SequentialAnimation on opacity {
            loops: Animation.Infinite
            NumberAnimation { to: 0.55; duration: 2200; easing.type: Easing.InOutSine }
            NumberAnimation { to: 0.20; duration: 2200; easing.type: Easing.InOutSine }
        }
    }

    Rectangle {
        id: card
        anchors.centerIn: parent
        width: Math.min(root.width - 64, 480)
        height: cardLayout.implicitHeight + 64
        radius: 20
        color: root.panelColor
        border.color: Qt.rgba(0.776, 0.353, 0.196, 0.45)
        border.width: 1

        // Corner accents
        Rectangle { width: 42; height: 2; color: root.accent; anchors.left: parent.left; anchors.top: parent.top; anchors.leftMargin: 20; anchors.topMargin: -1 }
        Rectangle { width: 2; height: 42; color: root.accent; anchors.left: parent.left; anchors.top: parent.top; anchors.topMargin: 20; anchors.leftMargin: -1 }
        Rectangle { width: 42; height: 2; color: root.accent; anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.rightMargin: 20; anchors.bottomMargin: -1 }
        Rectangle { width: 2; height: 42; color: root.accent; anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.rightMargin: -1; anchors.bottomMargin: 20 }

        ColumnLayout {
            id: cardLayout
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.leftMargin: 32
            anchors.rightMargin: 32
            anchors.topMargin: 28
            spacing: 14

            // Brand header
            RowLayout {
                Layout.fillWidth: true
                spacing: 16

                Image {
                    source: root.resolveAsset(root.logoSource, "logo.png")
                    Layout.preferredWidth: 58
                    Layout.preferredHeight: 58
                    fillMode: Image.PreserveAspectFit
                    smooth: true
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2

                    Text {
                        text: "WELCOME TO LITHOS"
                        color: root.textPrimary
                        font.family: "Cascadia Code"
                        font.pixelSize: 20
                        font.bold: true
                        font.letterSpacing: 1.5
                        Layout.fillWidth: true
                        elide: Text.ElideRight
                    }

                    Text {
                        text: "Sign in to start your session"
                        color: root.textMuted
                        font.family: "Cascadia Code"
                        font.pixelSize: 11
                        Layout.fillWidth: true
                        elide: Text.ElideRight
                    }
                }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 1
                color: Qt.rgba(0.776, 0.353, 0.196, 0.28)
            }

            // Username
            Text {
                text: "USERNAME"
                color: root.textMuted
                font.family: "Cascadia Code"
                font.pixelSize: 10
                font.letterSpacing: 1.5
            }

            TextField {
                id: userField
                Layout.fillWidth: true
                Layout.preferredHeight: 46
                text: userModel.lastUser.length > 0 ? userModel.lastUser : (root.showLiveHint ? "lithos" : "")
                placeholderText: "Username"
                placeholderTextColor: Qt.rgba(0.655, 0.690, 0.720, 0.7)
                color: root.textPrimary
                selectionColor: "#A7B0B7"
                selectedTextColor: "#1B2733"
                font.family: "Cascadia Code"
                font.pixelSize: 14
                selectByMouse: true
                leftPadding: 14
                rightPadding: 14
                inputMethodHints: Qt.ImhNoAutoUppercase | Qt.ImhNoPredictiveText

                background: Rectangle {
                    color: root.fieldColor
                    radius: 9
                    border.width: 1
                    border.color: userField.activeFocus ? root.accent : Qt.rgba(0.655, 0.690, 0.720, 0.45)

                    Behavior on border.color { ColorAnimation { duration: 120 } }
                }

                onAccepted: passwordField.forceActiveFocus()
                Keys.onTabPressed: {
                    passwordField.forceActiveFocus();
                    event.accepted = true;
                }
            }

            // Password
            Text {
                text: "PASSWORD"
                color: root.textMuted
                font.family: "Cascadia Code"
                font.pixelSize: 10
                font.letterSpacing: 1.5
            }

            TextField {
                id: passwordField
                Layout.fillWidth: true
                Layout.preferredHeight: 46
                placeholderText: "Password"
                placeholderTextColor: Qt.rgba(0.655, 0.690, 0.720, 0.7)
                color: root.textPrimary
                selectionColor: "#A7B0B7"
                selectedTextColor: "#1B2733"
                echoMode: TextInput.Password
                passwordCharacter: "\u2022"
                font.family: "Cascadia Code"
                font.pixelSize: 14
                selectByMouse: true
                leftPadding: 14
                rightPadding: 14
                inputMethodHints: Qt.ImhHiddenText | Qt.ImhNoAutoUppercase | Qt.ImhNoPredictiveText

                background: Rectangle {
                    color: root.fieldColor
                    radius: 9
                    border.width: 1
                    border.color: passwordField.activeFocus ? root.accent : Qt.rgba(0.655, 0.690, 0.720, 0.45)

                    Behavior on border.color { ColorAnimation { duration: 120 } }
                }

                onAccepted: root.doLogin()
            }

            // Session
            Text {
                text: "SESSION"
                color: root.textMuted
                font.family: "Cascadia Code"
                font.pixelSize: 10
                font.letterSpacing: 1.5
            }

            ComboBox {
                id: sessionCombo
                Layout.fillWidth: true
                Layout.preferredHeight: 42
                model: sessionModel
                textRole: "name"
                currentIndex: sessionModel.lastIndex >= 0 ? sessionModel.lastIndex : 0
                font.family: "Cascadia Code"
                font.pixelSize: 12
                hoverEnabled: true

                background: Rectangle {
                    color: root.fieldColor
                    radius: 9
                    border.width: 1
                    border.color: sessionCombo.activeFocus ? root.accent : Qt.rgba(0.655, 0.690, 0.720, 0.45)
                }

                contentItem: Text {
                    leftPadding: 14
                    rightPadding: 34
                    text: sessionCombo.displayText
                    color: root.textPrimary
                    font: sessionCombo.font
                    verticalAlignment: Text.AlignVCenter
                    elide: Text.ElideRight
                }

                indicator: Text {
                    x: sessionCombo.width - width - 14
                    y: sessionCombo.topPadding + (sessionCombo.availableHeight - height) / 2
                    text: "\u25BE"
                    color: root.accent
                    font.pixelSize: 14
                }

                delegate: ItemDelegate {
                    width: sessionCombo.width
                    height: 38
                    highlighted: sessionCombo.highlightedIndex === index

                    contentItem: Text {
                        text: model[sessionCombo.textRole] !== undefined ? model[sessionCombo.textRole] : (model.name !== undefined ? model.name : modelData)
                        color: root.textPrimary
                        font: sessionCombo.font
                        verticalAlignment: Text.AlignVCenter
                        elide: Text.ElideRight
                    }

                    background: Rectangle {
                        color: highlighted ? Qt.rgba(0.776, 0.353, 0.196, 0.14) : "transparent"
                    }
                }

                popup: Popup {
                    y: sessionCombo.height + 4
                    width: sessionCombo.width
                    implicitHeight: Math.min(contentItem.implicitHeight + 8, 260)
                    padding: 4

                    contentItem: ListView {
                        clip: true
                        implicitHeight: contentHeight
                        model: sessionCombo.popup.visible ? sessionCombo.delegateModel : null
                        currentIndex: sessionCombo.highlightedIndex
                        boundsBehavior: Flickable.StopAtBounds
                        ScrollIndicator.vertical: ScrollIndicator { }
                    }

                    background: Rectangle {
                        color: "#1B2733"
                        border.color: Qt.rgba(0.776, 0.353, 0.196, 0.45)
                        border.width: 1
                        radius: 9
                    }
                }
            }

            // Status / error
            Text {
                id: errorMessage
                Layout.fillWidth: true
                Layout.minimumHeight: 16
                text: ""
                visible: text.length > 0
                color: root.danger
                font.family: "Cascadia Code"
                font.pixelSize: 11
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.WordWrap
            }

            // Login button
            Button {
                id: loginButton
                Layout.fillWidth: true
                Layout.preferredHeight: 48
                Layout.topMargin: 2
                enabled: !root.busy
                hoverEnabled: true
                text: root.busy ? "SIGNING IN..." : "SIGN IN"
                font.family: "Cascadia Code"
                font.pixelSize: 13
                font.bold: true
                font.letterSpacing: 2

                contentItem: Text {
                    text: loginButton.text
                    color: loginButton.down ? "#F6F0E4" : "#1B2733"
                    font: loginButton.font
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }

                background: Rectangle {
                    radius: 9
                    color: loginButton.down ? "#5F6A73"
                         : loginButton.hovered ? "#A7B0B7"
                         : "#F6F0E4"
                    border.width: 1
                    border.color: root.accent
                    opacity: loginButton.enabled ? 1.0 : 0.6

                    Behavior on color { ColorAnimation { duration: 120 } }
                }

                HoverHandler { cursorShape: Qt.PointingHandCursor }
                onClicked: root.doLogin()
            }

            // Live-session credential hint (enabled only by a live overlay)
            Rectangle {
                visible: root.showLiveHint
                Layout.fillWidth: true
                Layout.preferredHeight: 30
                radius: 7
                color: Qt.rgba(0.776, 0.353, 0.196, 0.10)
                border.color: Qt.rgba(0.776, 0.353, 0.196, 0.28)
                border.width: 1

                Text {
                    anchors.centerIn: parent
                    text: "LIVE LOGIN  //  username: lithos   password: lithos"
                    color: root.accentSoft
                    font.family: "Cascadia Code"
                    font.pixelSize: 10
                    font.letterSpacing: 0.6
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
            }

            // Power actions (only shown when the greeter allows them)
            RowLayout {
                Layout.alignment: Qt.AlignHCenter
                Layout.topMargin: 2
                spacing: 8
                visible: sddm.canPowerOff || sddm.canReboot || sddm.canSuspend || sddm.canHibernate

                PowerButton {
                    text: "POWER OFF"
                    visible: sddm.canPowerOff
                    onClicked: sddm.powerOff()
                }

                PowerButton {
                    text: "RESTART"
                    visible: sddm.canReboot
                    onClicked: sddm.reboot()
                }

                PowerButton {
                    text: "SUSPEND"
                    visible: sddm.canSuspend
                    onClicked: sddm.suspend()
                }
            }
        }
    }

    // -----------------------------------------------------------------------
    // Footer
    // -----------------------------------------------------------------------
    RowLayout {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.leftMargin: 36
        anchors.rightMargin: 36
        anchors.bottomMargin: 24

        Text {
            text: "LITHOS LINUX  //  ARCH LINUX BASE"
            color: Qt.rgba(0.655, 0.690, 0.720, 0.70)
            font.family: "Cascadia Code"
            font.pixelSize: 10
            font.letterSpacing: 1.5
        }

        Item { Layout.fillWidth: true }

        Text {
            text: sddm.hostName.length > 0 ? "HOST // " + sddm.hostName : "LITHOS LINUX"
            color: Qt.rgba(0.655, 0.690, 0.720, 0.70)
            font.family: "Cascadia Code"
            font.pixelSize: 10
            font.letterSpacing: 1.5
        }
    }

    // Compact power button used in the card
    component PowerButton: Button {
        id: powerButton
        hoverEnabled: true
        implicitHeight: 32
        implicitWidth: Math.max(96, powerLabel.implicitWidth + 24)
        font.family: "Cascadia Code"
        font.pixelSize: 10
        font.bold: true
        font.letterSpacing: 1

        contentItem: Text {
            id: powerLabel
            text: powerButton.text
            color: powerButton.hovered ? "#F6F0E4" : "#A7B0B7"
            font: powerButton.font
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }

        background: Rectangle {
            radius: 7
            color: powerButton.hovered ? Qt.rgba(0.776, 0.353, 0.196, 0.16) : Qt.rgba(0.078, 0.114, 0.149, 0.65)
            border.color: powerButton.hovered ? "#C65A32" : Qt.rgba(0.655, 0.690, 0.720, 0.35)
            border.width: 1
        }

        HoverHandler { cursorShape: Qt.PointingHandCursor }
    }
}
