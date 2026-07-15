import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import QtGraphicalEffects 1.15

Item {
    id: root
    
    // Cyberpunk colors
    readonly property color colorAccent: "#00d9ff"
    readonly property color colorPrimary: "#1a1a2e"
    readonly property color colorSecondary: "#16213e"
    readonly property color colorText: "#e0e0e0"
    readonly property color colorHighlight: "#00d9ff"
    readonly property color colorDark: "#0a0a0a"
    
    // Background
    Rectangle {
        anchors.fill: parent
        color: colorDark
    }
    
    // Background image with blur
    Image {
        id: backgroundImage
        anchors.fill: parent
        source: config.LoginBackground || "/usr/share/wallpapers/lithos/contents/images/1920x1080.png"
        fillMode: Image.PreserveAspectCrop
        
        visible: false
    }
    
    FastBlur {
        anchors.fill: backgroundImage
        source: backgroundImage
        radius: 30
        transparentBorder: true
    }
    
    // Main content
    ColumnLayout {
        anchors.centerIn: parent
        spacing: 30
        width: 400
        
        // Logo
        Image {
            Layout.alignment: Qt.AlignHCenter
            source: "logo.svg"
            Layout.preferredWidth: 120
            Layout.preferredHeight: 120
        }
        
        // Title
        Text {
            Layout.alignment: Qt.AlignHCenter
            text: "LITHOS"
            font.family: "Cascadia Code"
            font.pixelSize: 36
            font.bold: true
            color: colorAccent
            style: Text.Outline
            styleColor: colorDark
        }
        
        // Subtitle
        Text {
            Layout.alignment: Qt.AlignHCenter
            text: "A Futuristic Linux Distribution"
            font.family: "Cascadia Code"
            font.pixelSize: 12
            color: colorText
            opacity: 0.7
        }
        
        // Spacer
        Item { Layout.preferredHeight: 20 }
        
        // Username field
        TextField {
            id: usernameField
            Layout.fillWidth: true
            Layout.preferredHeight: 50
            placeholderText: "Username"
            font.family: "Cascadia Code"
            font.pixelSize: 14
            color: colorText
            placeholderTextColor: Qt.rgba(colorText.r, colorText.g, colorText.b, 0.5)
            
            background: Rectangle {
                color: Qt.rgba(colorPrimary.r, colorPrimary.g, colorPrimary.b, 0.8)
                border.color: usernameField.activeFocus ? colorAccent : Qt.rgba(colorAccent.r, colorAccent.g, colorAccent.b, 0.3)
                border.width: 1
                radius: 5
                
                // Glow effect when focused
                Rectangle {
                    anchors.fill: parent
                    anchors.margins: -2
                    color: "transparent"
                    border.color: usernameField.activeFocus ? colorAccent : "transparent"
                    border.width: 1
                    radius: 7
                    opacity: 0.5
                }
            }
            
            Keys.onReturnPressed: passwordField.forceActiveFocus()
            Keys.onEnterPressed: passwordField.forceActiveFocus()
        }
        
        // Password field
        TextField {
            id: passwordField
            Layout.fillWidth: true
            Layout.preferredHeight: 50
            placeholderText: "Password"
            font.family: "Cascadia Code"
            font.pixelSize: 14
            color: colorText
            placeholderTextColor: Qt.rgba(colorText.r, colorText.g, colorText.b, 0.5)
            echoMode: TextInput.Password
            
            background: Rectangle {
                color: Qt.rgba(colorPrimary.r, colorPrimary.g, colorPrimary.b, 0.8)
                border.color: passwordField.activeFocus ? colorAccent : Qt.rgba(colorAccent.r, colorAccent.g, colorAccent.b, 0.3)
                border.width: 1
                radius: 5
                
                Rectangle {
                    anchors.fill: parent
                    anchors.margins: -2
                    color: "transparent"
                    border.color: passwordField.activeFocus ? colorAccent : "transparent"
                    border.width: 1
                    radius: 7
                    opacity: 0.5
                }
            }
            
            Keys.onReturnPressed: loginButton.clicked()
            Keys.onEnterPressed: loginButton.clicked()
        }
        
        // Login button
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 50
            color: loginButton.pressed ? Qt.darker(colorAccent, 1.2) : (loginButton.hovered ? Qt.lighter(colorAccent, 1.1) : colorAccent)
            radius: 5
            
            Behavior on color {
                ColorAnimation { duration: 200 }
            }
            
            Text {
                anchors.centerIn: parent
                text: "LOGIN"
                font.family: "Cascadia Code"
                font.pixelSize: 14
                font.bold: true
                color: colorDark
            }
            
            MouseArea {
                id: loginButton
                anchors.fill: parent
                hoverEnabled: true
                onClicked: {
                    // Attempt login
                    sddm.login(usernameField.text, passwordField.text, sddm.lastSession())
                }
            }
            
            // Glow effect
            Rectangle {
                anchors.fill: parent
                anchors.margins: -3
                color: "transparent"
                border.color: colorAccent
                border.width: 1
                radius: 8
                opacity: 0.3
            }
        }
        
        // Session selector
        ComboBox {
            id: sessionCombo
            Layout.fillWidth: true
            Layout.preferredHeight: 40
            model: sddm.sessions
            textRole: "display"
            
            font.family: "Cascadia Code"
            font.pixelSize: 12
            
            background: Rectangle {
                color: Qt.rgba(colorSecondary.r, colorSecondary.g, colorSecondary.b, 0.8)
                border.color: Qt.rgba(colorAccent.r, colorAccent.g, colorAccent.b, 0.3)
                border.width: 1
                radius: 5
            }
            
            contentItem: Text {
                leftPadding: 10
                text: sessionCombo.displayText
                font: sessionCombo.font
                color: colorText
                verticalAlignment: Text.AlignVCenter
            }
        }
        
        // Power buttons
        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            spacing: 20
            
            // Reboot button
            Rectangle {
                Layout.preferredWidth: 80
                Layout.preferredHeight: 40
                color: rebootArea.hovered ? Qt.lighter(colorAccent, 1.1) : Qt.rgba(colorPrimary.r, colorPrimary.g, colorPrimary.b, 0.8)
                border.color: Qt.rgba(colorAccent.r, colorAccent.g, colorAccent.b, 0.3)
                border.width: 1
                radius: 5
                
                Text {
                    anchors.centerIn: parent
                    text: "REBOOT"
                    font.family: "Cascadia Code"
                    font.pixelSize: 10
                    color: colorText
                }
                
                MouseArea {
                    id: rebootArea
                    anchors.fill: parent
                    hoverEnabled: true
                    onClicked: sddm.reboot()
                }
            }
            
            // Shutdown button
            Rectangle {
                Layout.preferredWidth: 80
                Layout.preferredHeight: 40
                color: shutdownArea.hovered ? Qt.lighter("#ff0055", 1.1) : Qt.rgba(colorPrimary.r, colorPrimary.g, colorPrimary.b, 0.8)
                border.color: Qt.rgba("#ff0055".r, "#ff0055".g, "#ff0055".b, 0.3)
                border.width: 1
                radius: 5
                
                Text {
                    anchors.centerIn: parent
                    text: "SHUTDOWN"
                    font.family: "Cascadia Code"
                    font.pixelSize: 10
                    color: "#ff0055"
                }
                
                MouseArea {
                    id: shutdownArea
                    anchors.fill: parent
                    hoverEnabled: true
                    onClicked: sddm.powerOff()
                }
            }
        }
        
        // Clock
        Text {
            Layout.alignment: Qt.AlignHCenter
            id: clock
            text: Qt.formatDateTime(new Date(), "hh:mm:ss")
            font.family: "Cascadia Code"
            font.pixelSize: 24
            color: colorAccent
            
            Timer {
                interval: 1000
                running: true
                repeat: true
                onTriggered: clock.text = Qt.formatDateTime(new Date(), "hh:mm:ss")
            }
        }
        
        // Date
        Text {
            Layout.alignment: Qt.AlignHCenter
            text: Qt.formatDateTime(new Date(), "yyyy-MM-dd")
            font.family: "Cascadia Code"
            font.pixelSize: 12
            color: colorText
            opacity: 0.7
        }
    }
    
    // Animated background elements
    Rectangle {
        id: circle1
        x: 50
        y: 50
        width: 100
        height: 100
        color: "transparent"
        border.color: Qt.rgba(colorAccent.r, colorAccent.g, colorAccent.b, 0.1)
        border.width: 1
        radius: 50
        
        NumberAnimation on rotation {
            from: 0
            to: 360
            duration: 20000
            loops: Animation.Infinite
        }
    }
    
    Rectangle {
        id: circle2
        x: root.width - 150
        y: root.height - 150
        width: 150
        height: 150
        color: "transparent"
        border.color: Qt.rgba("#ff00ff".r, "#ff00ff".g, "#ff00ff".b, 0.1)
        border.width: 1
        radius: 75
        
        NumberAnimation on rotation {
            from: 360
            to: 0
            duration: 25000
            loops: Animation.Infinite
        }
    }
}
