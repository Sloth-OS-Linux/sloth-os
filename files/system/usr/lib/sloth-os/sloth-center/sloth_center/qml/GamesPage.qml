// Games: per-game settings (FPS display, performance mode, upscaling) for Steam
// games and Windows programs. The technical details (Proton, Wine) are not visible.
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Kirigami.ScrollablePage {
    id: page
    title: L.t("Games")
    // Fresh every time the page opens: a program removed (or marked) in Programs must not stay here
    Component.onCompleted: {
        games.refresh();
        // sloth-center --page games --game <id>: the game's settings at once (the "closed right after it started"
        // notification)
        if (typeof startGame !== "undefined" && startGame !== "")
            openGame(startGame);
    }

    // A game's settings (also when Sloth Center was started again with --game: Main.qml)
    function openGame(id) {
        if (!games.games.some(g => g.id === id))
            return;
        gameDialog.gameId = id;
        gameDialog.open();
    }

    function play(game) {
        if (game.source === "windows")
            winprograms.launch(game.id.slice(4));
        else
            games.play(game.id);
    }

    actions: [
        Kirigami.Action {
            text: L.t("Refresh")
            icon.name: "view-refresh"
            onTriggered: { games.refresh(); games.refreshDrives() }
        }
    ]

    ColumnLayout {
        spacing: Kirigami.Units.largeSpacing * 2

        QQC2.Label {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            opacity: 0.8
            text: L.t("Here you can choose for each game whether to show the FPS, give the game more power, and upscale it. The change takes effect the next time the game starts.")
        }

        Kirigami.InlineMessage {
            Layout.fillWidth: true
            type: Kirigami.MessageType.Information
            visible: games.steamRunning
            text: L.t("Steam is running. Close it first to change the settings of Steam games.")
            actions: [
                Kirigami.Action {
                    text: L.t("Close Steam")
                    icon.name: "application-exit"
                    onTriggered: { games.closeSteam(); refreshLater.start(); }
                }
            ]
        }
        Kirigami.PlaceholderMessage {
            Layout.fillWidth: true
            visible: games.games.length === 0
            icon.name: "input-gamepad"
            text: L.t("No games installed yet")
            explanation: L.t("Your Steam games and Windows games appear here. Is a Windows game missing? Mark it as a game in Programs.")
            // nothing is preinstalled, not even Steam: the first step is picking the game stores in Sloth Welcome
            helpfulAction: Kirigami.Action {
                enabled: !games.steamInstalled
                text: L.t("Get Steam and other game stores")
                icon.name: "list-add"
                onTriggered: installedApps.getMore()
            }
        }

        // --- The library: every game with its cover; a click starts it, the gear opens its settings -------------
        Flow {
            Layout.fillWidth: true
            spacing: Kirigami.Units.largeSpacing
            Repeater {
                model: games.games
                delegate: QQC2.ItemDelegate {
                    id: tile
                    required property var modelData
                    readonly property string sourceText: ({
                        steam: "Steam", epic: "Epic Games", gog: "GOG", amazon: "Amazon Games",
                        windows: L.t("Windows program"), flatpak: L.t("App") })[modelData.source] || ""
                    width: Kirigami.Units.gridUnit * 9
                    padding: Kirigami.Units.smallSpacing
                    onClicked: page.play(modelData)
                    QQC2.ToolTip.visible: hovered
                    QQC2.ToolTip.text: L.tf("Start {game}", { game: modelData.name })
                    QQC2.ToolTip.delay: Kirigami.Units.toolTipDelay
                    contentItem: ColumnLayout {
                        spacing: Kirigami.Units.smallSpacing
                        // the cover (2:3, as stores show them); without one: the icon and the name
                        Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredHeight: width * 1.5
                            radius: Kirigami.Units.cornerRadius
                            color: Kirigami.Theme.alternateBackgroundColor
                            border.color: Qt.alpha(Kirigami.Theme.textColor, 0.12)
                            clip: true
                            Image {
                                id: cover
                                anchors.fill: parent
                                anchors.margins: 1
                                visible: status === Image.Ready
                                source: tile.modelData.cover ? "file://" + tile.modelData.cover : ""
                                fillMode: Image.PreserveAspectCrop
                                asynchronous: true
                                sourceSize.width: 360
                            }
                            ColumnLayout {
                                anchors.centerIn: parent
                                width: parent.width - Kirigami.Units.gridUnit
                                visible: !cover.visible
                                spacing: Kirigami.Units.smallSpacing
                                Kirigami.Icon {
                                    Layout.alignment: Qt.AlignHCenter
                                    source: tile.modelData.icon || (tile.modelData.source === "steam" ? "steam"
                                            : tile.modelData.source === "windows" ? "application-x-ms-dos-executable"
                                            : ["epic", "gog", "amazon"].includes(tile.modelData.source)
                                              ? "com.heroicgameslauncher.hgl" : "input-gamepad")
                                    fallback: "input-gamepad"
                                    implicitWidth: Kirigami.Units.iconSizes.huge
                                    implicitHeight: Kirigami.Units.iconSizes.huge
                                }
                                QQC2.Label {
                                    Layout.fillWidth: true
                                    horizontalAlignment: Text.AlignHCenter
                                    wrapMode: Text.Wrap
                                    maximumLineCount: 3
                                    elide: Text.ElideRight
                                    font.bold: true
                                    text: tile.modelData.name
                                }
                            }
                            RowLayout {
                                anchors { left: parent.left; right: parent.right; bottom: parent.bottom
                                          margins: Kirigami.Units.smallSpacing }
                                QQC2.Button {
                                    icon.name: "media-playback-start"
                                    text: L.t("Play")
                                    highlighted: true
                                    onClicked: page.play(tile.modelData)
                                }
                                Item { Layout.fillWidth: true }
                                QQC2.Button {
                                    visible: tile.modelData.settings === true
                                    icon.name: "configure"
                                    text: L.t("Settings")
                                    display: QQC2.AbstractButton.IconOnly
                                    QQC2.ToolTip.visible: hovered
                                    QQC2.ToolTip.text: text
                                    onClicked: { gameDialog.gameId = tile.modelData.id; gameDialog.open(); }
                                }
                            }
                        }
                        QQC2.Label {
                            Layout.fillWidth: true
                            horizontalAlignment: Text.AlignHCenter
                            elide: Text.ElideRight
                            text: tile.modelData.name
                        }
                        QQC2.Label {
                            Layout.fillWidth: true
                            horizontalAlignment: Text.AlignHCenter
                            elide: Text.ElideRight
                            opacity: 0.7
                            font: Kirigami.Theme.smallFont
                            // "Steam · 🟢 Runs well"
                            // a game that didn't start says so instead of the reports' verdict
                            text: [tile.sourceText,
                                   tile.modelData.doctor && tile.modelData.doctor.failures > 0 && tile.modelData.doctor.status !== "works"
                                   ? "⚠️ " + L.t("Didn't start")
                                   : tile.modelData.check && tile.modelData.check.badgeText
                                     ? tile.modelData.check.mark + " " + tile.modelData.check.badgeText : ""]
                                  .filter(t => t !== "").join(" · ")
                        }
                    }
                }
            }
        }

        // --- Game mode: set up for the game by itself while one runs (game_mode_ctl.py, /usr/libexec/sloth-os/game-mode)
        Kirigami.AbstractCard {
            Layout.fillWidth: true
            contentItem: ColumnLayout {
                spacing: Kirigami.Units.smallSpacing
                RowLayout {
                    Layout.fillWidth: true
                    Kirigami.Icon {
                        source: "input-gamepad"
                        implicitWidth: Kirigami.Units.iconSizes.medium
                        implicitHeight: Kirigami.Units.iconSizes.medium
                    }
                    Kirigami.Heading { level: 3; Layout.fillWidth: true; text: L.t("Game mode") }
                    QQC2.Switch {
                        checked: gameMode.enabled
                        onToggled: {
                            gameMode.setEnabled(checked);
                            checked = Qt.binding(() => gameMode.enabled);
                        }
                    }
                }
                QQC2.Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    text: L.t("While a game runs, Sloth OS gets the computer ready for it by itself: notifications wait, the game gets more power (the best performance mode when plugged in), and updates and backups wait until you stop playing. Afterwards everything goes back.")
                }
                Kirigami.InlineMessage {
                    Layout.fillWidth: true
                    visible: gameMode.enabled && gameMode.playing !== ""
                    type: Kirigami.MessageType.Positive
                    text: L.tf("Game mode is on now: {game}", { game: gameMode.playing })
                }
            }
        }

        // --- Sharing what fixed a game: both switches, the same card as on the Windows programs page --------
        SharingCard {}

        // --- TV mode: Steam's big-screen interface (/usr/libexec/sloth-os/tv-session; from here with --on-desktop) ---
        Kirigami.AbstractCard {
            Layout.fillWidth: true
            visible: games.steamInstalled
            contentItem: ColumnLayout {
                spacing: Kirigami.Units.smallSpacing
                RowLayout {
                    Kirigami.Icon {
                        source: "video-television"
                        fallback: "input-gamepad"
                        implicitWidth: Kirigami.Units.iconSizes.medium
                        implicitHeight: Kirigami.Units.iconSizes.medium
                    }
                    Kirigami.Heading { level: 3; Layout.fillWidth: true; text: L.t("TV mode") }
                }
                QQC2.Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    text: L.t("Steam's big-screen interface on the whole screen, made for a controller and a TV, like a game console. Your games from other stores are there too. Leaving it brings back the desktop as you left it.")
                }
                QQC2.Button {
                    icon.name: "view-fullscreen"
                    text: L.t("Open it on the whole screen now")
                    onClicked: games.openBigPicture()
                }
            }
        }

        // --- Drives for games: another drive as a Steam library (games.py addGameDrive; app-storage games-drive) ---
        Kirigami.AbstractCard {
            Layout.fillWidth: true
            visible: games.steamInstalled
            Component.onCompleted: games.refreshDrives()
            contentItem: ColumnLayout {
                spacing: Kirigami.Units.smallSpacing
                RowLayout {
                    Kirigami.Icon {
                        source: "drive-harddisk"
                        implicitWidth: Kirigami.Units.iconSizes.medium
                        implicitHeight: Kirigami.Units.iconSizes.medium
                    }
                    Kirigami.Heading { level: 3; Layout.fillWidth: true; text: L.t("Drives for games") }
                }
                QQC2.Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    text: L.t("Steam puts games on the system disk. Another drive in this computer can hold them too: then Steam offers it when you install a game, and games can move there.")
                }
                // game-launcher-drives: these launchers see every drive, other apps only through Open/Save windows
                QQC2.Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    opacity: 0.7
                    text: L.t("Steam, Heroic, Lutris and Bottles can use every drive in this computer and USB drives too, so your games can be on any of them. Other apps reach your drives only through the Open and Save windows: that keeps your files safe from them.")
                }
                QQC2.Label {
                    visible: games.gameDrives.length === 0
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    opacity: 0.7
                    text: L.t("There's no other suitable drive in this computer: it has to be an internal drive with a Linux file system (e.g. Btrfs or ext4).")
                }
                Repeater {
                    model: games.gameDrives
                    delegate: RowLayout {
                        required property var modelData
                        Layout.fillWidth: true
                        QQC2.Label {
                            Layout.fillWidth: true
                            elide: Text.ElideRight
                            text: modelData.name + " · " + modelData.free
                        }
                        Kirigami.Icon {
                            visible: modelData.added
                            source: "checkmark"
                            implicitWidth: Kirigami.Units.iconSizes.small
                            implicitHeight: Kirigami.Units.iconSizes.small
                        }
                        QQC2.Label {
                            visible: modelData.added
                            text: L.t("Steam uses it")
                        }
                        QQC2.BusyIndicator {
                            visible: games.addingDrive === modelData.path
                            running: visible
                            implicitWidth: Kirigami.Units.iconSizes.medium
                            implicitHeight: Kirigami.Units.iconSizes.medium
                        }
                        QQC2.Button {
                            visible: !modelData.added && games.addingDrive !== modelData.path
                            enabled: !games.steamRunning && games.addingDrive === ""
                            icon.name: "list-add"
                            text: L.t("Use it for games")
                            onClicked: games.addGameDrive(modelData.path)
                        }
                        QQC2.Button {
                            visible: modelData.added && modelData.others > 0 && !games.movingAll
                            enabled: !games.steamRunning && games.movingId === ""
                            icon.name: "go-next"
                            text: L.t("Move all games here")
                            onClicked: games.moveAllTo(modelData.path)
                        }
                    }
                }
                QQC2.Label {
                    visible: games.movingAll !== ""
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    text: games.moveAllText
                }
                QQC2.ProgressBar {
                    visible: games.movingAll !== ""
                    Layout.fillWidth: true
                    from: 0; to: 100
                    value: games.moveAllPercent
                }
            }
        }

        // --- "Will it run?": how well a game runs, from other players' reports (sloth_common.game_check) ---
        Kirigami.AbstractCard {
            Layout.fillWidth: true
            contentItem: ColumnLayout {
                spacing: Kirigami.Units.smallSpacing
                Kirigami.Heading { level: 3; text: L.t("Will it run?") }
                QQC2.Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    opacity: 0.7
                    text: L.t("Type a game's name to see how well it runs on Sloth OS, based on other players' reports.")
                }
                Kirigami.SearchField {
                    id: checkField
                    Layout.fillWidth: true
                    enabled: games.checkState === "ready"
                    placeholderText: L.t("Game name")
                    // the list is searched at once (a few milliseconds): every key press shows the matches
                    onTextChanged: checkResults.model = games.checkSearch(text)
                }
                QQC2.Label {
                    visible: games.checkState !== "ready"
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    opacity: 0.7
                    text: games.checkState === "loading" ? L.t("Downloading the game list…")
                        : L.t("The game list hasn't been downloaded yet. It downloads by itself when the computer is online.")
                }
                QQC2.Label {
                    visible: checkField.text.trim().length >= 2 && checkResults.count === 0 && games.checkState === "ready"
                    opacity: 0.7
                    text: L.t("No game found with that name.")
                }
                Repeater {
                    id: checkResults
                    model: []
                    delegate: ColumnLayout {
                        required property var modelData
                        Layout.fillWidth: true
                        Layout.topMargin: Kirigami.Units.smallSpacing
                        spacing: 0
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: Kirigami.Units.smallSpacing
                            QQC2.Label { text: modelData.mark }
                            QQC2.Label { font.bold: true; text: modelData.badgeText }
                            QQC2.Label { text: "·"; opacity: 0.5 }
                            QQC2.Label { Layout.fillWidth: true; elide: Text.ElideRight; text: modelData.name }
                        }
                        Repeater {
                            model: modelData.lines
                            delegate: QQC2.Label {
                                required property string modelData
                                Layout.fillWidth: true
                                Layout.leftMargin: Kirigami.Units.gridUnit * 1.5
                                wrapMode: Text.Wrap
                                opacity: 0.8
                                text: modelData
                            }
                        }
                    }
                }
                QQC2.Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    opacity: 0.5
                    font: Kirigami.Theme.smallFont
                    text: L.t("Data: ProtonDB (ODbL) and AreWeAntiCheatYet (MIT), updated monthly.")
                }
            }
        }
        Kirigami.InlineMessage {
            Layout.fillWidth: true
            type: Kirigami.MessageType.Error
            visible: games.errorText !== ""
            text: games.errorText
        }
        Kirigami.InlineMessage {
            Layout.fillWidth: true
            type: Kirigami.MessageType.Positive
            visible: games.infoText !== ""
            text: games.infoText
        }

        // --- Game clips: the last moments of a game saved with a shortcut (game_clips.py, GPU Screen Recorder) -----
        Kirigami.AbstractCard {
            Layout.fillWidth: true
            contentItem: ColumnLayout {
                spacing: Kirigami.Units.largeSpacing
                RowLayout {
                    Layout.fillWidth: true
                    Kirigami.Heading { level: 3; Layout.fillWidth: true; text: L.t("Game clips") }
                    QQC2.Switch {
                        visible: gameClips.installed && gameClips.busy === ""
                        checked: gameClips.enabled
                        onToggled: {
                            if (checked) gameClips.turnOn(); else gameClips.turnOff();
                            checked = Qt.binding(() => gameClips.enabled)
                        }
                    }
                }
                QQC2.Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    opacity: 0.8
                    text: L.t("Like the Game Bar on Windows: while a game runs, its last moments are kept, and a shortcut saves them as a video. Nothing is written until you press it.")
                }
                QQC2.Button {
                    visible: !gameClips.enabled && gameClips.busy === ""
                    icon.name: "media-record"
                    text: gameClips.installed ? L.t("Turn on") : L.t("Turn on (installs GPU Screen Recorder, 27 MB)")
                    onClicked: gameClips.turnOn()
                }
                QQC2.Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    visible: gameClips.busy === "install"
                    opacity: 0.8
                    text: L.t("Click Install in Discover. Game clips turn on by themselves when it is installed.")
                }
                Kirigami.InlineMessage {
                    Layout.fillWidth: true
                    type: Kirigami.MessageType.Information
                    visible: gameClips.busy === "setup"
                    text: L.t("KDE now asks which screen Game clips may see. Choose your screen and keep \"Allow restoring\" ticked, so it is asked only once.")
                }
                QQC2.ProgressBar {
                    Layout.fillWidth: true
                    visible: gameClips.busy === "setup"
                    indeterminate: true
                }
                GridLayout {
                    Layout.fillWidth: true
                    visible: gameClips.enabled && gameClips.busy === ""
                    columns: 2
                    columnSpacing: Kirigami.Units.largeSpacing
                    QQC2.Label { font.bold: true; text: "Meta+Alt+G" }
                    QQC2.Label {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        text: L.t("Save the last moments of the game")
                    }
                    QQC2.Label { font.bold: true; text: "Meta+Alt+V" }
                    QQC2.Label {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        text: L.t("Start a recording, or stop and save it")
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    visible: gameClips.enabled && gameClips.busy === ""
                    QQC2.Label { text: L.t("Clip length:") }
                    QQC2.ComboBox {
                        id: clipLength
                        model: gameClips.lengths
                        displayText: lengthText(gameClips.seconds)
                        currentIndex: gameClips.lengths.indexOf(gameClips.seconds)
                        delegate: QQC2.ItemDelegate {
                            required property var modelData
                            width: clipLength.width
                            text: clipLength.lengthText(modelData)
                        }
                        onActivated: index => gameClips.setSeconds(gameClips.lengths[index])
                        function lengthText(s) {
                            return s < 60 ? L.tf("{n} seconds", {n: s}) : (s === 60 ? L.t("1 minute") : L.tf("{n} minutes", {n: s / 60}))
                        }
                    }
                    Item { Layout.fillWidth: true }
                    QQC2.Button {
                        icon.name: "folder-open"
                        text: L.t("Open folder")
                        onClicked: gameClips.openFolder()
                    }
                }
                QQC2.Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    visible: gameClips.statusText !== "" && gameClips.busy === ""
                    opacity: 0.8
                    text: gameClips.statusText
                }
                Kirigami.InlineMessage {
                    Layout.fillWidth: true
                    type: Kirigami.MessageType.Error
                    visible: gameClips.errorText !== ""
                    text: gameClips.errorText
                }
                Kirigami.InlineMessage {
                    Layout.fillWidth: true
                    type: Kirigami.MessageType.Positive
                    visible: gameClips.infoText !== "" && gameClips.busy === ""
                    text: gameClips.infoText
                }
            }
        }

        // --- Play on your TV or phone: streaming in the home (game_stream.py, Sunshine; Moonlight on the TV) -----------
        // Hidden until Flathub's Sunshine has the fix for the stream hanging when a device connects (#6044, only in
        // its prereleases now; ROADMAP "Playing on the TV or a phone"). sloth-game-stream.service does nothing while
        // streaming was never turned on, so the rest can stay.
        Kirigami.AbstractCard {
            Layout.fillWidth: true
            visible: false
            contentItem: ColumnLayout {
                spacing: Kirigami.Units.largeSpacing
                RowLayout {
                    Layout.fillWidth: true
                    Kirigami.Heading { level: 3; Layout.fillWidth: true; text: L.t("Play on your TV or phone") }
                    QQC2.Switch {
                        visible: gameStream.installed && gameStream.busy !== "install" && gameStream.busy !== "setup"
                        checked: gameStream.enabled
                        onToggled: {
                            if (checked) gameStream.turnOn(); else gameStream.turnOff();
                            checked = Qt.binding(() => gameStream.enabled)
                        }
                    }
                }
                QQC2.Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    opacity: 0.8
                    text: L.t("The game runs on this computer, and a TV, phone, tablet or another computer in your home shows it. You play there with a controller or the touch screen. Both have to be on the same home network.")
                }
                QQC2.Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    visible: !gameStream.enabled
                    opacity: 0.8
                    text: L.t("Turning it on lets Sunshine, the app that streams, see the screen and move the pointer without asking each time: that is how the TV shows the game and how your controller reaches it. Only the devices you pair with a code can connect.")
                }
                QQC2.Button {
                    visible: !gameStream.enabled && gameStream.busy === ""
                    icon.name: "video-television"
                    text: gameStream.installed ? L.t("Turn on") : L.t("Turn on (installs Sunshine, 37 MB)")
                    onClicked: gameStream.turnOn()
                }
                QQC2.Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    visible: gameStream.busy === "install"
                    opacity: 0.8
                    text: L.t("Click Install in Discover. Streaming turns on by itself when it is installed.")
                }
                QQC2.ProgressBar {
                    Layout.fillWidth: true
                    visible: gameStream.busy === "setup"
                    indeterminate: true
                }

                // not a home network: say so, and offer to mark it as home in one click (same as Disks → Networks)
                Kirigami.InlineMessage {
                    Layout.fillWidth: true
                    type: Kirigami.MessageType.Warning
                    visible: gameStream.enabled && gameStream.busy === ""
                             && ["public", "unknown"].indexOf(gameStream.networkKind) >= 0
                    text: L.tf("Streaming works only on your home network, so nobody on a café's or hotel's Wi-Fi can see this computer. \"{network}\" is marked as public. If it's your home network, mark it as home.", { network: gameStream.networkName || L.t("This network") })
                    actions: [
                        Kirigami.Action {
                            icon.name: "go-home"
                            text: L.t("This is my home network")
                            enabled: gameStream.networkKey !== "" && !sharing.busy
                            onTriggered: sharing.setNetworkKind(gameStream.networkKey, "home")
                        }
                    ]
                }
                Kirigami.InlineMessage {
                    Layout.fillWidth: true
                    type: Kirigami.MessageType.Warning
                    visible: gameStream.enabled && gameStream.busy === "" && gameStream.networkKind === "offline"
                    text: L.t("This computer isn't connected to a network. Connect it to your home Wi-Fi or plug in a cable.")
                }

                // a TV or phone waits for its code
                Repeater {
                    model: gameStream.enabled ? gameStream.pending : []
                    delegate: Kirigami.AbstractCard {
                        id: pairCard
                        required property var modelData
                        Layout.fillWidth: true
                        contentItem: ColumnLayout {
                            spacing: Kirigami.Units.smallSpacing
                            QQC2.Label {
                                Layout.fillWidth: true
                                wrapMode: Text.Wrap
                                font.bold: true
                                text: L.tf("{device} wants to play on this computer", { device: pairCard.modelData.name })
                            }
                            QQC2.Label {
                                Layout.fillWidth: true
                                wrapMode: Text.Wrap
                                text: L.tf("Type the 4-digit code that Moonlight shows on {device}:", { device: pairCard.modelData.name })
                            }
                            RowLayout {
                                QQC2.TextField {
                                    id: pinField
                                    implicitWidth: Kirigami.Units.gridUnit * 6
                                    maximumLength: 4
                                    inputMethodHints: Qt.ImhDigitsOnly
                                    validator: RegularExpressionValidator { regularExpression: /[0-9]{0,4}/ }
                                    placeholderText: "0000"
                                    onAccepted: connectButton.clicked()
                                }
                                QQC2.Button {
                                    id: connectButton
                                    icon.name: "network-connect"
                                    text: L.t("Connect")
                                    enabled: pinField.text.length === 4 && gameStream.busy === ""
                                    onClicked: gameStream.pair(pairCard.modelData.id, pinField.text, pairCard.modelData.name)
                                }
                                QQC2.BusyIndicator {
                                    visible: gameStream.busy === "pair"
                                    implicitHeight: connectButton.implicitHeight
                                }
                            }
                        }
                    }
                }

                // how to start, step by step: always visible while on, the user may come back weeks later
                ColumnLayout {
                    Layout.fillWidth: true
                    visible: gameStream.enabled && gameStream.busy === ""
                    spacing: Kirigami.Units.smallSpacing
                    Kirigami.Heading { level: 4; text: L.t("How to play on a TV or phone") }
                    GridLayout {
                        Layout.fillWidth: true
                        columns: 2
                        columnSpacing: Kirigami.Units.largeSpacing
                        rowSpacing: Kirigami.Units.smallSpacing
                        QQC2.Label { font.bold: true; text: "1."; Layout.alignment: Qt.AlignTop }
                        QQC2.Label {
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            text: L.t("On the TV, phone or tablet, install the free Moonlight app from its app store (Google Play, the App Store, or the TV's own store). On another computer, get it from moonlight-stream.org.")
                        }
                        QQC2.Label { font.bold: true; text: "2."; Layout.alignment: Qt.AlignTop }
                        QQC2.Label {
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            text: L.tf("Open Moonlight. This computer shows up in it as \"{name}\". Select it.", { name: gameStream.computerName })
                        }
                        QQC2.Label { font.bold: true; text: "3."; Layout.alignment: Qt.AlignTop }
                        QQC2.Label {
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            text: L.t("The first time, Moonlight shows a 4-digit code and says to type it in Sunshine's web page. Type it here instead: a box for it appears on this card (and a notification). Click Connect. This is needed only once for each device.")
                        }
                        QQC2.Label { font.bold: true; text: "4."; Layout.alignment: Qt.AlignTop }
                        QQC2.Label {
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            text: L.t("In Moonlight, choose \"Desktop\". The TV now shows this computer's screen: start a game as usual. With a controller, Steam's Big Picture mode is the easiest to use. To stop, press Ctrl+Alt+Shift+Q (on a phone: the back button).")
                        }
                    }
                    QQC2.Label {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        opacity: 0.8
                        text: L.t("Tip: for the smoothest picture, connect this computer to the router with a cable, and keep the TV or phone close to the router.")
                    }
                }

                // the paired devices
                ColumnLayout {
                    Layout.fillWidth: true
                    visible: gameStream.enabled && gameStream.devices.length > 0
                    spacing: Kirigami.Units.smallSpacing
                    Kirigami.Heading { level: 4; text: L.t("Paired devices") }
                    Repeater {
                        model: gameStream.devices
                        delegate: RowLayout {
                            id: deviceRow
                            required property var modelData
                            Layout.fillWidth: true
                            Kirigami.Icon {
                                source: "video-television"
                                implicitWidth: Kirigami.Units.iconSizes.smallMedium
                                implicitHeight: implicitWidth
                            }
                            QQC2.Label { Layout.fillWidth: true; elide: Text.ElideRight; text: deviceRow.modelData.name }
                            QQC2.Button {
                                icon.name: "list-remove"
                                text: L.t("Remove")
                                QQC2.ToolTip.visible: hovered
                                QQC2.ToolTip.text: L.t("It can't connect any more until you pair it again with a new code.")
                                onClicked: gameStream.forget(deviceRow.modelData.uuid, deviceRow.modelData.name)
                            }
                        }
                    }
                }

                QQC2.Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    visible: gameStream.statusText !== "" && gameStream.busy === ""
                    opacity: 0.8
                    text: gameStream.statusText
                }
                Kirigami.InlineMessage {
                    Layout.fillWidth: true
                    type: Kirigami.MessageType.Error
                    visible: gameStream.errorText !== ""
                    text: gameStream.errorText
                }
                Kirigami.InlineMessage {
                    Layout.fillWidth: true
                    type: Kirigami.MessageType.Positive
                    visible: gameStream.infoText !== "" && gameStream.busy === ""
                    text: gameStream.infoText
                }
            }
        }

        // --- Mods: Limo, a mod manager for Nexus Mods, and the steps in its own words (mods.py) ---------------------
        Kirigami.AbstractCard {
            Layout.fillWidth: true
            contentItem: ColumnLayout {
                spacing: Kirigami.Units.largeSpacing
                Kirigami.Heading { level: 3; Layout.fillWidth: true; text: L.t("Mods") }
                QQC2.Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    opacity: 0.8
                    text: L.t("Mods change or add to a game: fixes, new items, better graphics. Limo, a free mod manager, installs them from Nexus Mods (nexusmods.com) and can take them out again. The game's own files are kept, so turning a mod off brings the game back as it was.")
                }
                QQC2.Button {
                    visible: !mods.installed && mods.busy === ""
                    icon.name: "run-build-install"
                    text: L.t("Install Limo")
                    onClicked: mods.install()
                }
                QQC2.Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    visible: mods.busy === "install"
                    opacity: 0.8
                    text: L.t("Click Install in Discover. The steps appear here when it is installed.")
                }
                Kirigami.InlineMessage {
                    Layout.fillWidth: true
                    type: Kirigami.MessageType.Warning
                    visible: mods.installed && !mods.linksReady
                    text: L.t("Nexus Mods' \"Mod Manager Download\" button opens another program now, not Limo.")
                    actions: [
                        Kirigami.Action {
                            icon.name: "emblem-default"
                            text: L.t("Use Limo for it")
                            onTriggered: mods.useForLinks()
                        }
                    ]
                }
                Flow {
                    Layout.fillWidth: true
                    visible: mods.installed
                    spacing: Kirigami.Units.smallSpacing
                    QQC2.Button {
                        icon.name: "applications-games"
                        text: L.t("Open Limo")
                        onClicked: mods.openLimo()
                    }
                    QQC2.Button {
                        icon.name: "dialog-password"
                        text: L.t("Get your Nexus Mods API key")
                        onClicked: mods.openApiKeyPage()
                    }
                    QQC2.Button {
                        icon.name: "folder-open"
                        text: L.t("Open the Mods folder")
                        onClicked: mods.openFolder()
                    }
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    visible: mods.installed
                    spacing: Kirigami.Units.smallSpacing
                    Kirigami.Heading { level: 4; text: L.t("How to add mods") }
                    GridLayout {
                        Layout.fillWidth: true
                        columns: 2
                        columnSpacing: Kirigami.Units.largeSpacing
                        rowSpacing: Kirigami.Units.smallSpacing
                        QQC2.Label { font.bold: true; text: "1."; Layout.alignment: Qt.AlignTop }
                        QQC2.Label {
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            text: L.t("Add the game to Limo. The first time Limo opens, it asks for one (\"New Application\"); later click the + button next to \"Application\". Click \"Import from Steam\", select the game and click OK.")
                        }
                        QQC2.Label { font.bold: true; text: "2."; Layout.alignment: Qt.AlignTop }
                        QQC2.Label {
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            text: L.tf("At \"Staging directory\", click the folder button, open the \"{folder}\" folder in your home folder, make a new folder named after the game and choose it. Limo keeps this game's mods there. Then click OK.", { folder: L.t("Mods") })
                        }
                        QQC2.Label { font.bold: true; text: "3."; Layout.alignment: Qt.AlignTop }
                        QQC2.Label {
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            text: L.t("Once only: connect Limo to your Nexus Mods account. Click \"Get your Nexus Mods API key\" above, sign in, and copy the personal API key at the bottom of the page. In Limo, click the settings button (top right), open the \"NexusMods\" tab, click \"Set API key\" and paste it.")
                        }
                        QQC2.Label { font.bold: true; text: "4."; Layout.alignment: Qt.AlignTop }
                        QQC2.Label {
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            text: L.t("On nexusmods.com, open a mod's Files tab and click \"Mod Manager Download\". The browser asks whether to open Limo: allow it. Limo downloads the mod and shows \"Install Mod\": click OK.")
                        }
                        QQC2.Label { font.bold: true; text: "5."; Layout.alignment: Qt.AlignTop }
                        QQC2.Label {
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            text: L.t("In Limo, click \"Deploy\". This puts the mods into the game; then start the game as usual. To take a mod out, untick it in Limo and click \"Deploy\" again.")
                        }
                    }
                    QQC2.Label {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        opacity: 0.8
                        text: L.t("Good to know: Limo finds games from Steam by itself. Read each mod's page first: many mods need another mod or a tool to work, and the page says which. If a game doesn't start after adding mods, untick the newest one and click Deploy.")
                    }
                }
                Kirigami.InlineMessage {
                    Layout.fillWidth: true
                    type: Kirigami.MessageType.Error
                    visible: mods.errorText !== ""
                    text: mods.errorText
                }
                Kirigami.InlineMessage {
                    Layout.fillWidth: true
                    type: Kirigami.MessageType.Positive
                    visible: mods.infoText !== ""
                    text: mods.infoText
                }
            }
        }

        // --- Game saves: an hourly backup of every game's saves (game_saves.py, Ludusavi) ------------------------
        Kirigami.AbstractCard {
            Layout.fillWidth: true
            contentItem: ColumnLayout {
                spacing: Kirigami.Units.largeSpacing
                RowLayout {
                    Layout.fillWidth: true
                    Kirigami.Heading { level: 3; Layout.fillWidth: true; text: L.t("Game saves") }
                    QQC2.Switch {
                        visible: gameSaves.installed
                        checked: gameSaves.enabled
                        onToggled: {
                            if (checked) gameSaves.turnOn(); else gameSaves.turnOff();
                            checked = Qt.binding(() => gameSaves.enabled)
                        }
                    }
                }
                QQC2.Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    opacity: 0.8
                    text: L.t("Many games keep their saves only on this computer, without a cloud copy. Sloth OS can back them up every hour, for Steam, Heroic and your Windows games, and put an earlier save back if a game breaks it.")
                }
                QQC2.Button {
                    visible: !gameSaves.installed || !gameSaves.enabled
                    icon.name: "document-save"
                    text: gameSaves.installed ? L.t("Turn on") : L.t("Turn on (installs Ludusavi, 43 MB)")
                    onClicked: gameSaves.turnOn()
                }
                QQC2.Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    visible: !gameSaves.installed && gameSaves.enabled
                    opacity: 0.8
                    text: L.t("Click Install in Discover. The backup starts by itself when Ludusavi is installed.")
                }
                RowLayout {
                    Layout.fillWidth: true
                    visible: gameSaves.installed && gameSaves.enabled
                    QQC2.Label { Layout.fillWidth: true; opacity: 0.8; text: gameSaves.lastBackup }
                    QQC2.Button {
                        icon.name: "document-save"
                        text: L.t("Back up now")
                        enabled: gameSaves.busy === "" || gameSaves.busy === "list"
                        onClicked: gameSaves.backupNow()
                    }
                    QQC2.Button {
                        icon.name: "folder-open"
                        text: L.t("Open folder")
                        onClicked: gameSaves.openFolder()
                    }
                }
                QQC2.ProgressBar {
                    Layout.fillWidth: true
                    visible: gameSaves.busy === "backup" || gameSaves.busy === "restore"
                    indeterminate: true
                }
                Kirigami.InlineMessage {
                    Layout.fillWidth: true
                    type: Kirigami.MessageType.Error
                    visible: gameSaves.errorText !== ""
                    text: gameSaves.errorText
                }
                Kirigami.InlineMessage {
                    Layout.fillWidth: true
                    type: Kirigami.MessageType.Positive
                    visible: gameSaves.infoText !== "" && gameSaves.busy === ""
                    text: gameSaves.infoText
                }
                Repeater {
                    model: gameSaves.enabled ? gameSaves.saves : []
                    delegate: RowLayout {
                        id: saveRow
                        required property var modelData
                        Layout.fillWidth: true
                        spacing: Kirigami.Units.largeSpacing
                        Kirigami.Icon { source: "input-gamepad"; implicitWidth: Kirigami.Units.iconSizes.smallMedium; implicitHeight: implicitWidth }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 0
                            QQC2.Label { Layout.fillWidth: true; elide: Text.ElideRight; text: saveRow.modelData.name }
                            QQC2.Label {
                                Layout.fillWidth: true
                                opacity: 0.7
                                text: [saveRow.modelData.when, saveRow.modelData.size].filter(t => t !== "").join(" · ")
                            }
                        }
                        QQC2.Button {
                            icon.name: "edit-undo"
                            text: L.t("Restore")
                            enabled: gameSaves.busy === "" || gameSaves.busy === "list"
                            onClicked: { confirmRestore.game = saveRow.modelData.name; confirmRestore.open(); }
                        }
                    }
                }
            }
        }
    }

    // A game's settings (FPS, performance mode, upscaling, moving to another drive): the card it always had
    Kirigami.Dialog {
        id: gameDialog
        property string gameId: ""
        readonly property var game: games.games.find(g => g.id === gameId) || null
        title: game ? game.name : ""
        preferredWidth: Kirigami.Units.gridUnit * 34
        padding: Kirigami.Units.largeSpacing
        standardButtons: Kirigami.Dialog.Close
        ColumnLayout {
            // the dialog sizes itself from its content: a width of its own, the height from the card
            implicitWidth: Kirigami.Units.gridUnit * 32
            spacing: Kirigami.Units.largeSpacing
            Repeater {
                model: gameDialog.game ? [gameDialog.game] : []
                delegate: Kirigami.AbstractCard {
                    id: gameCard
                    required property var modelData
                    readonly property bool locked: gameCard.modelData.source === "steam" && games.steamRunning
                    property var moveTargets: []  // filled by "Move to another drive…": the choices shown
                    Layout.fillWidth: true
                    contentItem: ColumnLayout {
                        spacing: Kirigami.Units.largeSpacing
                        // --- What's wrong with the game? (games.py, sloth_common.steam_doctor) ----------------
                        Kirigami.AbstractCard {
                            id: doctorCard
                            readonly property var d: gameCard.modelData.doctor || ({})
                            Layout.fillWidth: true
                            visible: d.failures > 0
                            contentItem: ColumnLayout {
                                spacing: Kirigami.Units.smallSpacing
                                RowLayout {
                                    Kirigami.Icon {
                                        source: doctorCard.d.status === "works" ? "emblem-ok-symbolic" : "dialog-warning"
                                        implicitWidth: Kirigami.Units.iconSizes.smallMedium
                                        implicitHeight: Kirigami.Units.iconSizes.smallMedium
                                    }
                                    Kirigami.Heading { level: 4; text: L.t("What's wrong with the game?") }
                                }
                                QQC2.Label {
                                    Layout.fillWidth: true
                                    wrapMode: Text.Wrap
                                    text: L.tf("Closed right after starting: {count} × so far, the last time after {seconds} seconds.",
                                               { count: doctorCard.d.failures || 0, seconds: doctorCard.d.lastSeconds || 0 })
                                }
                                QQC2.Label {
                                    Layout.fillWidth: true
                                    wrapMode: Text.Wrap
                                    font.bold: true
                                    text: doctorCard.d.native
                                          ? L.t("This is the game's Linux version, so Sloth OS can't change how it starts. In Steam, the game's Properties → Installed Files → Verify integrity of game files often helps.")
                                          : doctorCard.d.status === "works"
                                            ? L.tf("It works with this: {fix}.", { fix: doctorCard.d.stepText })
                                          : doctorCard.d.status === "trying"
                                            ? L.tf("Sloth OS is trying: {fix}. Start the game again to see whether it helps.", { fix: doctorCard.d.stepText })
                                          : doctorCard.d.status === "gave_up" || !doctorCard.d.canTry
                                            ? L.t("Nothing helped so far. The players' reports under Will it run? may tell more, and you can ask for help in Help and feedback.")
                                          : L.t("Sloth OS can try settings that often help, one after the other.")
                                }
                                // the shared knowledge's setting in use: how many players it worked for, and since when
                                QQC2.Label {
                                    Layout.fillWidth: true
                                    wrapMode: Text.Wrap
                                    visible: (doctorCard.d.sharedLine || "") !== ""
                                    text: doctorCard.d.sharedLine || ""
                                }
                                QQC2.Label {
                                    Layout.fillWidth: true
                                    wrapMode: Text.Wrap
                                    opacity: 0.7
                                    visible: !doctorCard.d.native && doctorCard.d.canTry === true
                                    text: L.t("For this, Steam closes for a moment, and the game starts again by itself.")
                                }
                                // it starts but doesn't work right: that fix failed too (other players hear of it with
                                // sharing for Steam games on)
                                QQC2.Label {
                                    Layout.fillWidth: true
                                    wrapMode: Text.Wrap
                                    opacity: 0.7
                                    visible: notRightButton.visible && doctorCard.d.sharing !== true
                                    text: L.t("With Steam games turned on under Share experiences, other players learn about it too.")
                                }
                                RowLayout {
                                    visible: games.fixingId === gameCard.modelData.id
                                    QQC2.BusyIndicator { running: parent.visible }
                                    QQC2.Label { text: L.t("Closing Steam and saving the setting…") }
                                }
                                Flow {
                                    Layout.fillWidth: true
                                    spacing: Kirigami.Units.smallSpacing
                                    visible: games.fixingId !== gameCard.modelData.id
                                    QQC2.Button {
                                        visible: !doctorCard.d.native && doctorCard.d.canTry === true && doctorCard.d.status !== "works"
                                        highlighted: true
                                        icon.name: "tools-wizard"
                                        text: doctorCard.d.changed ? L.t("Try the next fix") : L.t("Try a fix")
                                        onClicked: games.tryFix(gameCard.modelData.id)
                                    }
                                    QQC2.Button {
                                        id: notRightButton
                                        visible: !doctorCard.d.native && doctorCard.d.changed === true
                                                 && (doctorCard.d.status === "works" || doctorCard.d.status === "trying")
                                        icon.name: "dialog-warning"
                                        text: L.t("It starts, but doesn't work right")
                                        onClicked: games.notRight(gameCard.modelData.id)
                                    }
                                    QQC2.Button {
                                        visible: doctorCard.d.changed === true
                                        icon.name: "edit-undo"
                                        text: L.t("Undo the fixes")
                                        onClicked: games.undoFix(gameCard.modelData.id)
                                    }
                                    QQC2.Button {
                                        visible: doctorCard.d.changed !== true
                                        flat: true
                                        text: L.t("It was me who closed it")
                                        onClicked: games.forgetProblem(gameCard.modelData.id)
                                    }
                                }
                            }
                        }
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: Kirigami.Units.largeSpacing
                            Kirigami.Icon {
                                source: gameCard.modelData.source === "steam" ? "steam" : "application-x-ms-dos-executable"
                                fallback: "input-gamepad"
                                implicitWidth: Kirigami.Units.iconSizes.medium
                                implicitHeight: Kirigami.Units.iconSizes.medium
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 0
                                // the name is the dialog's title already
                                QQC2.Label {
                                    Layout.fillWidth: true
                                    opacity: 0.7
                                    elide: Text.ElideRight
                                    // "Steam · Main drive · 64 GB"
                                    text: [gameCard.modelData.source === "steam" ? L.t("Steam") : L.t("Windows program"),
                                           gameCard.modelData.place || "", gameCard.modelData.size || ""]
                                          .filter(s => s !== "").join(" · ")
                                }
                                // "Will it run?" for the installed game: the mark and the verdict
                                QQC2.Label {
                                    visible: !!gameCard.modelData.check && !!gameCard.modelData.check.badgeText
                                    Layout.fillWidth: true
                                    elide: Text.ElideRight
                                    text: visible ? gameCard.modelData.check.mark + " " + gameCard.modelData.check.badgeText : ""
                                }
                            }
                            // Moving a Steam game to another drive (sloth_common.apps.steam_library)
                            QQC2.Button {
                                visible: gameCard.modelData.movable === true && games.movingId !== gameCard.modelData.id
                                         && gameCard.moveTargets.length === 0
                                enabled: !games.steamRunning && games.movingId === ""
                                text: L.t("Move to another drive…")
                                icon.name: "folder-move"
                                onClicked: gameCard.moveTargets = games.moveTargets(gameCard.modelData.id)
                            }
                        }
                        // The drives it can go to, one button each
                        Flow {
                            visible: gameCard.moveTargets.length > 0
                            Layout.fillWidth: true
                            spacing: Kirigami.Units.smallSpacing
                            QQC2.Label {
                                height: implicitHeight
                                text: L.t("Move it to:")
                            }
                            Repeater {
                                model: gameCard.moveTargets
                                delegate: QQC2.Button {
                                    required property var modelData
                                    text: modelData.label + " (" + modelData.free + ")"
                                    icon.name: "drive-harddisk"
                                    onClicked: {
                                        games.moveGame(gameCard.modelData.id, modelData.path)
                                        gameCard.moveTargets = []
                                    }
                                }
                            }
                            QQC2.Button {
                                text: L.t("Cancel")
                                onClicked: gameCard.moveTargets = []
                            }
                        }
                        // While the game is moving: it may take a while for a big game
                        RowLayout {
                            visible: games.movingId === gameCard.modelData.id
                            Layout.fillWidth: true
                            spacing: Kirigami.Units.largeSpacing
                            QQC2.BusyIndicator { running: parent.visible }
                            QQC2.Label {
                                Layout.fillWidth: true
                                wrapMode: Text.Wrap
                                text: L.t("Moving the game… With a big game this can take a while. Don't start Steam until it is done.")
                            }
                        }
                        GridLayout {
                            Layout.fillWidth: true
                            enabled: !gameCard.locked
                            columns: 2
                            columnSpacing: Kirigami.Units.largeSpacing
                            QQC2.Label { Layout.fillWidth: true; wrapMode: Text.Wrap; text: L.t("Show FPS and performance while playing") }
                            QQC2.Switch {
                                checked: gameCard.modelData.fps
                                onToggled: games.setOption(gameCard.modelData.id, "fps", checked)
                            }
                            QQC2.Label { Layout.fillWidth: true; wrapMode: Text.Wrap; text: L.t("Performance mode (the computer focuses on the game)") }
                            QQC2.Switch {
                                checked: gameCard.modelData.performance
                                onToggled: games.setOption(gameCard.modelData.id, "performance", checked)
                            }
                            QQC2.Label {
                                Layout.fillWidth: true
                                wrapMode: Text.Wrap
                                text: L.t("Upscaling: the game runs at a lower resolution and is sharpened and enlarged. More FPS, slightly less sharp image.")
                            }
                            QQC2.ComboBox {
                                Layout.preferredWidth: Kirigami.Units.gridUnit * 11
                                model: [
                                    { value: "off", text: L.t("Off") },
                                    { value: "quality", text: L.t("Quality") },
                                    { value: "balanced", text: L.t("Balanced") },
                                    { value: "performance", text: L.t("Performance") }
                                ]
                                textRole: "text"
                                valueRole: "value"
                                // not indexOfValue(): that runs before the model is loaded, and returns -1 (empty field)
                                currentIndex: Math.max(0, model.findIndex(m => m.value === gameCard.modelData.upscale))
                                onActivated: games.setOption(gameCard.modelData.id, "upscale", currentValue)
                            }
                        }
                    }
                }
            }
        }
    }

    Kirigami.PromptDialog {
        id: confirmRestore
        property string game: ""
        title: L.tf("Put back the saved game of {game}?", { game: game })
        subtitle: L.t("The save on this computer is replaced by the newest backup. Close the game first. If you change your mind, File backup still has the save from before.")
        standardButtons: Kirigami.Dialog.NoButton
        customFooterActions: [
            Kirigami.Action {
                text: L.t("Restore")
                icon.name: "edit-undo"
                onTriggered: { gameSaves.restore(confirmRestore.game); confirmRestore.close(); }
            },
            Kirigami.Action {
                text: L.t("Cancel")
                icon.name: "dialog-cancel"
                onTriggered: confirmRestore.close()
            }
        ]
    }

    // Closing Steam takes a few seconds
    Timer {
        id: refreshLater
        interval: 5000
        onTriggered: games.refresh()
    }
}
