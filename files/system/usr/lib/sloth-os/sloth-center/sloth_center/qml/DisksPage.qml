// Disks: the drives' usage and health, deleting unneeded files.
import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Dialogs
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import SlothCommon

Kirigami.ScrollablePage {
    id: page
    property var navigation
    title: L.t("Disks")

    // Breeze colors, distinct in light and dark mode too
    readonly property var usageColors: ({ files: "#3daee9", games: "#f67400", windows: "#9b59b6", apps: "#27ae60",
                                          cache: "#fdbc4b", system: "#7f8c8d" })
    readonly property int keptVersions: updates.versions.filter(v => v.pinned && !v.booted).length

    // Moving the apps (appStorage): only when no app is open; otherwise runningDialog asks to close them first
    function whenClosed(action, target) {
        if (appStorage.checkRunning()) {
            runningDialog.action = action
            runningDialog.target = target
            runningDialog.open()
        } else if (action === "move") {
            appStorage.moveTo(target)
        } else if (action === "prepare") {
            appStorage.prepareAndMove(target)
        } else if (action === "rest") {
            appStorage.moveRest()
        } else {
            appStorage.moveBack()
        }
    }

    // Sharing on a public network asks first (publicNetworkDialog); thenAdd: the folder is chosen right after
    function askPublic(uuid, name, thenAdd) {
        publicNetworkDialog.uuid = uuid
        publicNetworkDialog.name = name
        publicNetworkDialog.thenAdd = thenAdd
        publicNetworkDialog.open()
    }

    Component.onCompleted: {
        if (!disks.usage.items) disks.measure()
        if (!netfolders.searched) netfolders.search()
        sharing.refresh()
    }

    // sloth-center --page disks:cleanup (the low space notification's "Clean up"): what could be deleted, shown
    property bool showCleanup: false
    function startAction(action) {
        if (action !== "cleanup")
            return
        showCleanup = true
        if (disks.cleanupItems.length === 0 && !disks.busy && !disks.scanning)
            disks.scanCleanup()
        else
            scrollToCleanup()
    }
    // when the list is there (the cards above it have their size by then)
    function scrollToCleanup() {
        showCleanup = false
        cleanupScroll.restart()
    }
    Timer {
        id: cleanupScroll
        interval: 300          // the list's rows have their height by then
        onTriggered: page.flickable.contentY = Math.max(0, Math.min(
            cleanupCard.y - Kirigami.Units.largeSpacing, page.flickable.contentHeight - page.flickable.height))
    }
    Connections {
        target: disks
        function onChanged() {
            if (page.showCleanup && !disks.scanning && disks.cleanupItems.length > 0)
                page.scrollToCleanup()
        }
    }

    // Back on the page (e.g. from the low space notification, with Sloth Center already open): fresh numbers.
    onVisibleChanged: if (visible) {
        disks.refresh()
        appStorage.refresh()
    }

    // Dolphin can add or remove a Samba usershare while this page is open.
    // The system service republishes the share list; refresh it periodically.
    Timer {
        interval: 3000
        repeat: true
        running: page.visible
        onTriggered: sharing.refresh()
    }

    actions: [
        Kirigami.Action {
            text: L.t("Refresh")
            icon.name: "view-refresh"
            onTriggered: {
                disks.refresh()
                sharing.refresh()
                appStorage.refresh()
            }
        }
    ]

    ColumnLayout {
        spacing: Kirigami.Units.largeSpacing * 2

        // --- What uses the space on the system disk ---------------------------------------------------
        Kirigami.AbstractCard {
            Layout.fillWidth: true
            contentItem: ColumnLayout {
                spacing: Kirigami.Units.largeSpacing
                RowLayout {
                    Kirigami.Heading { Layout.fillWidth: true; level: 3; text: L.t("What uses the space") }
                    QQC2.Button {
                        enabled: !disks.usageBusy
                        icon.name: "view-refresh"
                        text: L.t("Calculate again")
                        onClicked: disks.measure()
                    }
                }
                RowLayout {
                    visible: disks.usageBusy
                    spacing: Kirigami.Units.largeSpacing
                    QQC2.BusyIndicator { running: parent.visible }
                    QQC2.Label {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        text: L.t("Calculating… this can take a minute.")
                    }
                }
                // One bar, a part for each kind
                Rectangle {
                    id: usageBar
                    Layout.fillWidth: true
                    visible: (disks.usage.items || []).length > 0
                    implicitHeight: Kirigami.Units.gridUnit
                    radius: height / 2
                    clip: true
                    color: Kirigami.Theme.alternateBackgroundColor
                    Row {
                        anchors.fill: parent
                        Repeater {
                            model: disks.usage.items || []
                            delegate: Rectangle {
                                required property var modelData
                                width: usageBar.width * modelData.percent / 100
                                height: usageBar.height
                                color: page.usageColors[modelData.id] || Kirigami.Theme.disabledTextColor
                            }
                        }
                    }
                }
                GridLayout {
                    Layout.fillWidth: true
                    columns: 3
                    columnSpacing: Kirigami.Units.largeSpacing
                    Repeater {
                        model: disks.usage.items || []
                        delegate: RowLayout {
                            required property var modelData
                            Layout.fillWidth: true
                            spacing: Kirigami.Units.smallSpacing
                            Rectangle {
                                implicitWidth: Kirigami.Units.smallSpacing * 3
                                implicitHeight: implicitWidth
                                radius: width / 2
                                color: page.usageColors[modelData.id] || Kirigami.Theme.disabledTextColor
                            }
                            QQC2.Label { Layout.fillWidth: true; elide: Text.ElideRight; text: modelData.name }
                            QQC2.Label { text: modelData.size; opacity: 0.8 }
                        }
                    }
                }
                QQC2.Label {
                    visible: disks.usage.free !== undefined
                    text: L.tf("{free} free of {total}", { free: disks.usage.free || "", total: disks.usage.total || "" })
                }
                Kirigami.InlineMessage {
                    Layout.fillWidth: true
                    visible: page.keptVersions > 0
                    type: Kirigami.MessageType.Information
                    text: L.tf("{n} kept system version(s) take up extra space. If everything works, you can stop keeping the ones you no longer need.", { n: page.keptVersions })
                    actions: Kirigami.Action {
                        text: L.t("Show versions")
                        icon.name: "system-software-update"
                        onTriggered: page.navigation.openModule(page.navigation.modules.findIndex(m => m.id === "updates"))
                    }
                }
            }
        }

        // --- Where apps are stored: the apps on another internal drive, or back (app_storage.py) ---------------
        Kirigami.AbstractCard {
            id: appStorageCard
            Layout.fillWidth: true
            readonly property var info: appStorage.info
            readonly property string mode: info.mode || ""
            Component.onCompleted: appStorage.refresh()
            Connections {
                target: appStorage
                function onFinished() {
                    disks.measure()
                    disks.refresh()
                }
            }
            contentItem: ColumnLayout {
                spacing: Kirigami.Units.largeSpacing
                RowLayout {
                    Layout.fillWidth: true
                    spacing: Kirigami.Units.largeSpacing
                    Kirigami.Icon {
                        source: "folder-flatpak"
                        fallback: "applications-all"
                        implicitWidth: Kirigami.Units.iconSizes.medium
                        implicitHeight: implicitWidth
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: Kirigami.Units.smallSpacing
                        Kirigami.Heading { level: 3; text: L.t("Where apps are stored") }
                        QQC2.Label {
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            opacity: 0.8
                            visible: text !== ""
                            text: appStorageCard.mode === "system"
                                  ? (appStorageCard.info.size
                                     ? L.tf("On the system disk. The apps and their data take {size}.", { size: appStorageCard.info.size })
                                     : L.t("On the system disk."))
                                    + " " + L.t("If another drive in this computer has more room, they can live there. Discover and the Start menu work the same, and new apps go there too.")
                                  : appStorageCard.mode === "moved"
                                    ? L.tf("On {drive}. New apps go there too. Keep this drive in the computer: the apps need it.", { drive: appStorageCard.info.drive })
                                    : appStorageCard.mode === "manual" && appStorageCard.info.adoptable
                                      ? L.tf("On {drive}, moved there by hand earlier. Sloth Center can take it over: then it can bring the apps back, tells you when the drive is missing, and cleans up after deleted accounts. The apps stay where they are.", { drive: appStorageCard.info.drive })
                                    : appStorageCard.mode === "manual"
                                      ? L.tf("On {drive}, moved there by hand earlier. Sloth Center leaves that as it is.", { drive: appStorageCard.info.drive })
                                      : ""
                        }
                    }
                    QQC2.BusyIndicator {
                        visible: appStorage.loading && !appStorage.busy
                        running: visible
                    }
                }

                // The progress of a move
                ColumnLayout {
                    Layout.fillWidth: true
                    visible: appStorage.busy
                    spacing: Kirigami.Units.smallSpacing
                    QQC2.Label { Layout.fillWidth: true; wrapMode: Text.Wrap; text: appStorage.stageText }
                    QQC2.ProgressBar {
                        Layout.fillWidth: true
                        from: 0; to: 100
                        value: Math.max(0, appStorage.progress)
                        indeterminate: appStorage.progress <= 0
                    }
                    QQC2.Label {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        opacity: 0.7
                        text: L.t("Don't open apps or turn off the computer until it's done.")
                    }
                }

                Kirigami.InlineMessage {
                    Layout.fillWidth: true
                    visible: appStorageCard.mode === "missing" && !appStorage.busy
                    type: Kirigami.MessageType.Error
                    text: L.tf("The drive with the apps ({drive}) isn't connected, so the apps can't start. Connect it and restart the computer.", { drive: appStorageCard.info.drive || "" })
                    actions: Kirigami.Action {
                        text: L.t("Forget that drive…")
                        icon.name: "edit-delete"
                        onTriggered: forgetDialog.open()
                    }
                }
                Kirigami.InlineMessage {
                    Layout.fillWidth: true
                    visible: appStorageCard.mode === "moved" && (appStorageCard.info.pending || []).length > 0 && !appStorage.busy
                    type: Kirigami.MessageType.Information
                    text: L.tf("The apps of these accounts are still on the system disk: {names}", { names: (appStorageCard.info.pendingNames || []).join(", ") })
                    actions: Kirigami.Action {
                        text: L.t("Move them too")
                        icon.name: "go-next"
                        onTriggered: page.whenClosed("rest", "")
                    }
                }
                QQC2.Label {
                    Layout.fillWidth: true
                    visible: appStorageCard.mode === "system" && !appStorage.loading && !appStorage.busy
                             && (appStorageCard.info.targets || []).length === 0
                    wrapMode: Text.Wrap
                    opacity: 0.7
                    text: L.t("There's no other suitable drive in this computer: it has to be an internal drive with a Linux file system (e.g. Btrfs or ext4).")
                }
                // Drives that could hold the apps once erased (empty, or only NTFS/exFAT on them)
                QQC2.Label {
                    Layout.fillWidth: true
                    visible: (appStorageCard.info.erasable || []).length > 0 && !appStorage.busy
                    wrapMode: Text.Wrap
                    text: L.t("After erasing, the apps could go here:")
                }
                Repeater {
                    model: appStorage.busy ? [] : (appStorageCard.info.erasable || [])
                    delegate: RowLayout {
                        required property var modelData
                        Layout.fillWidth: true
                        QQC2.Label {
                            Layout.fillWidth: true
                            elide: Text.ElideRight
                            text: modelData.name + " · " + modelData.size
                        }
                        QQC2.Button {
                            icon.name: "edit-clear-all"
                            text: L.t("Prepare it for apps…")
                            onClicked: {
                                eraseDialog.drive = modelData
                                eraseUnderstood.checked = false
                                eraseDialog.open()
                            }
                        }
                    }
                }
                Kirigami.InlineMessage {
                    Layout.fillWidth: true
                    visible: appStorage.message !== "" && !appStorage.busy
                    type: appStorage.problem ? Kirigami.MessageType.Warning : Kirigami.MessageType.Positive
                    text: appStorage.message
                    actions: Kirigami.Action {
                        visible: appStorage.canRetry
                        icon.name: "view-refresh"
                        text: L.t("Try again")
                        onTriggered: appStorage.retry()
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    visible: !appStorage.busy
                    Item { Layout.fillWidth: true }
                    QQC2.Button {
                        visible: appStorageCard.mode === "system" && (appStorageCard.info.targets || []).length > 0
                        icon.name: "go-next"
                        text: L.t("Move to another drive…")
                        onClicked: moveAppsDialog.open()
                    }
                    QQC2.Button {
                        visible: appStorageCard.mode === "manual" && !!appStorageCard.info.adoptable
                        icon.name: "dialog-ok-apply"
                        text: L.t("Take it over")
                        onClicked: appStorage.adopt()
                    }
                    QQC2.Button {
                        visible: appStorageCard.mode === "moved"
                        icon.name: "go-previous"
                        text: L.t("Move back to the system disk…")
                        onClicked: moveBackDialog.open()
                    }
                }
            }
        }

        // Choosing the drive
        Kirigami.Dialog {
            id: moveAppsDialog
            padding: Kirigami.Units.largeSpacing
            title: L.t("Move apps to another drive")
            preferredWidth: Kirigami.Units.gridUnit * 30
            standardButtons: Kirigami.Dialog.NoButton
            property string chosen: ""
            // the first drive with enough room, unless the chosen one is still in the list
            function pick() {
                var t = (appStorageCard.info.targets || []).filter(d => d.enough)
                if (!t.some(d => d.path === chosen))
                    chosen = t.length > 0 ? t[0].path : ""
            }
            onOpened: {
                pick()
                appStorage.refresh()     // a drive just opened in the file manager shows up too
            }
            Connections {
                target: appStorage
                enabled: moveAppsDialog.opened
                function onChanged() { moveAppsDialog.pick() }
            }
            customFooterActions: [
                Kirigami.Action {
                    text: L.t("Move")
                    icon.name: "go-next"
                    enabled: moveAppsDialog.chosen !== ""
                    onTriggered: {
                        moveAppsDialog.close()
                        page.whenClosed("move", moveAppsDialog.chosen)
                    }
                },
                Kirigami.Action {
                    text: L.t("Cancel")
                    icon.name: "dialog-cancel"
                    onTriggered: moveAppsDialog.close()
                }
            ]
            ColumnLayout {
                spacing: Kirigami.Units.largeSpacing
                QQC2.Label {
                    Layout.fillWidth: true
                    Layout.preferredWidth: Kirigami.Units.gridUnit * 28
                    wrapMode: Text.Wrap
                    text: L.t("The apps, their settings and data go to the drive you choose, for every account on this computer. While they move, apps can't be used; big apps can take a while.")
                }
                Repeater {
                    model: appStorageCard.info.targets || []
                    delegate: QQC2.RadioButton {
                        required property var modelData
                        Layout.fillWidth: true
                        enabled: modelData.enough
                        checked: moveAppsDialog.chosen === modelData.path
                        text: modelData.name + " · " + (modelData.enough ? modelData.free
                                                        : L.tf("{free}, not enough", { free: modelData.free }))
                        onClicked: moveAppsDialog.chosen = modelData.path
                    }
                }
            }
        }

        // Something is open that must be closed first
        Kirigami.PromptDialog {
            id: runningDialog
            property string action: ""     // move (to target), rest (the accounts still on the system disk), back
            property string target: ""
            title: L.t("Close the open apps first")
            // own Label instead of subtitle: subtitle does not wrap, it makes the dialog as wide as the sentence
            QQC2.Label {
                Layout.preferredWidth: Kirigami.Units.gridUnit * 26
                wrapMode: Text.Wrap
                text: L.tf("These are open now: {apps}. Close them, or let Sloth Center close them (unsaved work in them is lost).",
                                  { apps: appStorage.runningApps.join(", ") })
            }
            standardButtons: Kirigami.Dialog.NoButton
            customFooterActions: [
                Kirigami.Action {
                    text: L.t("Close them and continue")
                    icon.name: "window-close"
                    onTriggered: {
                        runningDialog.close()
                        appStorage.closeRunning()
                        page.whenClosed(runningDialog.action, runningDialog.target)
                    }
                },
                Kirigami.Action {
                    text: L.t("Cancel")
                    icon.name: "dialog-cancel"
                    onTriggered: runningDialog.close()
                }
            ]
        }

        Kirigami.PromptDialog {
            id: eraseDialog
            property var drive: ({})
            title: L.tf("Erase {drive}?", { drive: drive.name || "" })
            ColumnLayout {
                spacing: Kirigami.Units.largeSpacing
                // own Label instead of subtitle: subtitle does not wrap, it makes the dialog as wide as the sentence
                QQC2.Label {
                    Layout.preferredWidth: Kirigami.Units.gridUnit * 26
                    wrapMode: Text.Wrap
                    text: L.tf("Everything on {drive} ({size}) is deleted, and it gets a Linux file system so the apps can live there. Windows can't read it after that.", { drive: eraseDialog.drive.name || "", size: eraseDialog.drive.size || "" })
                }
                Kirigami.InlineMessage {
                    Layout.preferredWidth: Kirigami.Units.gridUnit * 26
                    visible: !!eraseDialog.drive.hasData
                    type: Kirigami.MessageType.Warning
                    text: L.t("There are files on it now. Copy what you need somewhere else first.")
                }
                QQC2.CheckBox {
                    id: eraseUnderstood
                    Layout.preferredWidth: Kirigami.Units.gridUnit * 26
                    text: L.t("I understand that everything on this drive is deleted")
                }
            }
            standardButtons: Kirigami.Dialog.NoButton
            customFooterActions: [
                Kirigami.Action {
                    text: L.t("Erase and move the apps")
                    icon.name: "edit-delete"
                    enabled: eraseUnderstood.checked
                    onTriggered: {
                        eraseDialog.close()
                        page.whenClosed("prepare", eraseDialog.drive.device)
                    }
                },
                Kirigami.Action {
                    text: L.t("Cancel")
                    icon.name: "dialog-cancel"
                    onTriggered: eraseDialog.close()
                }
            ]
        }

        Kirigami.PromptDialog {
            id: moveBackDialog
            title: L.t("Move the apps back to the system disk?")
            // own Label instead of subtitle: subtitle does not wrap, it makes the dialog as wide as the sentence
            QQC2.Label {
                Layout.preferredWidth: Kirigami.Units.gridUnit * 26
                wrapMode: Text.Wrap
                text: L.t("The apps, their settings and data come back to the system disk, for every account. It needs as much free space there as they take on the other drive.")
            }
            standardButtons: Kirigami.Dialog.NoButton
            customFooterActions: [
                Kirigami.Action {
                    text: L.t("Move back")
                    icon.name: "go-previous"
                    onTriggered: {
                        moveBackDialog.close()
                        page.whenClosed("back", "")
                    }
                },
                Kirigami.Action {
                    text: L.t("Cancel")
                    icon.name: "dialog-cancel"
                    onTriggered: moveBackDialog.close()
                }
            ]
        }

        Kirigami.PromptDialog {
            id: forgetDialog
            title: L.t("Forget the drive with the apps?")
            // own Label instead of subtitle: subtitle does not wrap, it makes the dialog as wide as the sentence
            QQC2.Label {
                Layout.preferredWidth: Kirigami.Units.gridUnit * 26
                wrapMode: Text.Wrap
                text: L.t("Only if that drive is gone for good. The apps that were on it have to be installed again, then they go to the system disk.")
            }
            standardButtons: Kirigami.Dialog.NoButton
            customFooterActions: [
                Kirigami.Action {
                    text: L.t("Forget it")
                    icon.name: "edit-delete"
                    onTriggered: {
                        forgetDialog.close()
                        appStorage.forget()
                    }
                },
                Kirigami.Action {
                    text: L.t("Cancel")
                    icon.name: "dialog-cancel"
                    onTriggered: forgetDialog.close()
                }
            ]
        }

        Repeater {
            model: disks.drives
            delegate: Kirigami.AbstractCard {
                id: card
                required property var modelData
                Layout.fillWidth: true
                contentItem: ColumnLayout {
                    spacing: Kirigami.Units.largeSpacing
                    RowLayout {
                        spacing: Kirigami.Units.largeSpacing
                        Kirigami.Icon {
                            source: card.modelData.kind === L.t("Removable drive") ? "drive-removable-media" : "drive-harddisk"
                            implicitWidth: Kirigami.Units.iconSizes.large
                            implicitHeight: Kirigami.Units.iconSizes.large
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 0
                            Kirigami.Heading {
                                level: 3
                                Layout.fillWidth: true
                                elide: Text.ElideRight
                                text: card.modelData.system ? L.t("System disk") : card.modelData.label || card.modelData.name
                            }
                            QQC2.Label {
                                Layout.fillWidth: true
                                elide: Text.ElideRight
                                opacity: 0.7
                                text: card.modelData.kind + (card.modelData.system || card.modelData.label ? " · " + card.modelData.name : "")
                                      + (card.modelData.temp > 0 ? " · " + card.modelData.temp + " °C" : "")
                            }
                        }
                        Kirigami.Chip {
                            checkable: false
                            closable: false
                            icon.name: card.modelData.health === "ok" ? "checkmark" : "dialog-warning"
                            text: card.modelData.health === "ok" ? L.t("Healthy") : L.t("May be failing!")
                        }
                    }
                    QQC2.ProgressBar {
                        Layout.fillWidth: true
                        visible: card.modelData.usedPercent > 0
                        from: 0; to: 100
                        value: card.modelData.usedPercent
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        QQC2.Label { Layout.fillWidth: true; text: card.modelData.usageText }
                        QQC2.Button {
                            visible: card.modelData.openPath !== ""
                            text: L.t("Open")
                            icon.name: "folder-open"
                            onClicked: disks.openFolder(card.modelData.openPath)
                        }
                    }
                    Kirigami.InlineMessage {
                        Layout.fillWidth: true
                        visible: card.modelData.health !== "ok"
                        type: Kirigami.MessageType.Error
                        text: L.t("According to its own self-check, this drive may fail. Copy your important files somewhere else as soon as possible!")
                    }
                }
            }
        }

        // --- Network folders: a NAS or another computer's shared folder in the side panel (netfolders.py) ----
        Kirigami.AbstractCard {
            Layout.fillWidth: true
            contentItem: ColumnLayout {
                spacing: Kirigami.Units.largeSpacing
                RowLayout {
                    Layout.fillWidth: true
                    spacing: Kirigami.Units.largeSpacing
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: Kirigami.Units.smallSpacing
                        Kirigami.Heading { level: 3; text: L.t("Network folders") }
                        QQC2.Label {
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            opacity: 0.8
                            text: L.t("A NAS or another computer's shared folder, in the side panel of the file manager. It stays there after a restart too.")
                        }
                    }
                    QQC2.BusyIndicator {
                        visible: netfolders.searching || netfolders.adding
                        running: visible
                    }
                    QQC2.Button {
                        enabled: !netfolders.searching
                        icon.name: "network-workgroup"
                        text: L.t("Search the network")
                        onClicked: netfolders.search()
                    }
                }

                // The ones already added
                Repeater {
                    model: netfolders.folders
                    delegate: RowLayout {
                        id: folderRow
                        required property var modelData
                        Layout.fillWidth: true
                        spacing: Kirigami.Units.largeSpacing
                        Kirigami.Icon {
                            source: "folder-network"
                            implicitWidth: Kirigami.Units.iconSizes.medium
                            implicitHeight: implicitWidth
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 0
                            QQC2.Label { Layout.fillWidth: true; elide: Text.ElideRight; text: folderRow.modelData.name; font.bold: true }
                            QQC2.Label { Layout.fillWidth: true; elide: Text.ElideMiddle; opacity: 0.7; text: folderRow.modelData.url }
                        }
                        QQC2.Button {
                            text: L.t("Open")
                            icon.name: "folder-open"
                            onClicked: netfolders.open(folderRow.modelData.url)
                        }
                        QQC2.Button {
                            text: L.t("Remove")
                            icon.name: "list-remove"
                            QQC2.ToolTip.visible: hovered
                            QQC2.ToolTip.text: L.t("Only from the side panel. The files on the network aren't touched.")
                            onClicked: netfolders.removeFolder(folderRow.modelData.url)
                        }
                    }
                }

                // Found on the network (Avahi), not added yet
                Repeater {
                    model: netfolders.found
                    delegate: RowLayout {
                        id: foundRow
                        required property var modelData
                        Layout.fillWidth: true
                        spacing: Kirigami.Units.largeSpacing
                        Kirigami.Icon {
                            source: "network-server"
                            implicitWidth: Kirigami.Units.iconSizes.medium
                            implicitHeight: implicitWidth
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 0
                            QQC2.Label { Layout.fillWidth: true; elide: Text.ElideRight; text: foundRow.modelData.name; font.bold: true }
                            QQC2.Label {
                                Layout.fillWidth: true
                                wrapMode: Text.Wrap
                                opacity: foundRow.modelData.shares === 0 ? 1 : 0.7
                                color: foundRow.modelData.shares === 0 ? Kirigami.Theme.neutralTextColor : Kirigami.Theme.textColor
                                text: foundRow.modelData.shares === 0
                                      ? L.t("Found on your network, but it shares no folder now. Turn on sharing in its settings.")
                                      : L.t("Found on your network")
                            }
                        }
                        QQC2.Button {
                            enabled: !netfolders.adding
                            text: L.t("Add")
                            icon.name: "list-add"
                            onClicked: netfolders.addFolder(foundRow.modelData.url, foundRow.modelData.name)
                        }
                    }
                }
                QQC2.Label {
                    Layout.fillWidth: true
                    visible: !netfolders.searching && netfolders.searched && netfolders.found.length === 0
                    wrapMode: Text.Wrap
                    opacity: 0.7
                    text: L.t("No other computer shares folders on your network, or it doesn't announce itself. Type its address below.")
                }

                // By address: \\NAS\Photos, smb://…, nfs://…
                RowLayout {
                    Layout.fillWidth: true
                    spacing: Kirigami.Units.largeSpacing
                    QQC2.TextField {
                        id: addressField
                        Layout.fillWidth: true
                        placeholderText: L.tf("Address, e.g. {example}", { example: "\\\\NAS\\Photos" })
                        onAccepted: if (netfolders.isValid(text) && !netfolders.adding) netfolders.addFolder(text, "")
                    }
                    QQC2.Button {
                        enabled: netfolders.isValid(addressField.text) && !netfolders.adding
                        text: L.t("Add")
                        icon.name: "list-add"
                        onClicked: netfolders.addFolder(addressField.text, "")
                    }
                    Connections {
                        target: netfolders
                        function onAdded() { addressField.text = "" }
                    }
                }
                Kirigami.InlineMessage {
                    Layout.fillWidth: true
                    visible: netfolders.message !== ""
                    type: netfolders.problem ? Kirigami.MessageType.Warning : Kirigami.MessageType.Information
                    text: netfolders.message
                }
            }
        }

        // --- Sharing a folder on the home network; turning it on always asks for the password (sharing.py) ----
        Kirigami.AbstractCard {
            Layout.fillWidth: true
            contentItem: ColumnLayout {
                spacing: Kirigami.Units.largeSpacing
                RowLayout {
                    Layout.fillWidth: true
                    spacing: Kirigami.Units.largeSpacing
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: Kirigami.Units.smallSpacing
                        Kirigami.Heading { level: 3; text: L.t("Share a folder") }
                        QQC2.Label {
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            opacity: 0.8
                            text: L.t("Other computers at home (Windows, Mac, a TV) can open the folder. Only your home network can reach it, never the internet.")
                        }
                    }
                    QQC2.BusyIndicator {
                        visible: sharing.busy
                        running: visible
                    }
                    // Folder sharing on or off altogether (off: Samba stops, the computer is not on the network)
                    QQC2.Switch {
                        text: L.t("Folder sharing")
                        enabled: !sharing.busy
                        checked: sharing.enabled
                        onToggled: {
                            sharing.setEnabled(checked)
                            checked = Qt.binding(() => sharing.enabled)   // until it really changed
                        }
                    }
                }

                QQC2.Label {
                    Layout.fillWidth: true
                    visible: !sharing.enabled
                    wrapMode: Text.Wrap
                    text: L.t("Folder sharing is off: this computer doesn't show up on the network, and other computers can't open any folder on it.")
                }
                Kirigami.InlineMessage {
                    Layout.fillWidth: true
                    visible: sharing.enabled && sharing.onPublic && sharing.shares.length > 0
                    type: Kirigami.MessageType.Information
                    text: L.t("You're on a public network, so your shared folders are closed here.")
                    actions: Kirigami.Action {
                        text: L.t("Share on this network too")
                        icon.name: "folder-remote"
                        enabled: !sharing.busy
                        onTriggered: page.askPublic(sharing.publicNetwork.uuid, sharing.publicNetwork.name, false)
                    }
                }

                // The folders shared now
                Repeater {
                    model: sharing.enabled ? sharing.shares : []
                    delegate: RowLayout {
                        id: shareRow
                        required property var modelData
                        Layout.fillWidth: true
                        spacing: Kirigami.Units.largeSpacing
                        Kirigami.Icon {
                            source: "folder-remote"
                            implicitWidth: Kirigami.Units.iconSizes.medium
                            implicitHeight: implicitWidth
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 0
                            QQC2.Label { Layout.fillWidth: true; elide: Text.ElideMiddle; text: shareRow.modelData.path; font.bold: true }
                            QQC2.Label {
                                Layout.fillWidth: true
                                wrapMode: Text.Wrap
                                opacity: 0.7
                                text: L.tf("Open it from another computer: {address}", { address: shareRow.modelData.address })
                                      + (shareRow.modelData.guests ? " · " + L.t("Without a password") : "")
                                      + (shareRow.modelData.write ? " · " + L.t("Others can change files too") : "")
                                      + (shareRow.modelData.groups && shareRow.modelData.groups.length
                                         ? " · " + L.tf("Groups with access: {groups}",
                                                        { groups: shareRow.modelData.groups.map(g => g.name).join(", ") })
                                         : "")
                            }
                        }
                        QQC2.Button {
                            enabled: !sharing.busy
                            text: L.t("Stop sharing")
                            icon.name: "list-remove"
                            onClicked: sharing.removeShare(shareRow.modelData.name)
                        }
                    }
                }

                // Shared in Dolphin: waits until the user allows it with the password (file-sharing)
                Repeater {
                    model: sharing.enabled ? sharing.pending : []
                    delegate: RowLayout {
                        id: pendingRow
                        required property var modelData
                        Layout.fillWidth: true
                        spacing: Kirigami.Units.largeSpacing
                        Kirigami.Icon {
                            source: "folder-remote"
                            implicitWidth: Kirigami.Units.iconSizes.medium
                            implicitHeight: implicitWidth
                            opacity: 0.5
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 0
                            QQC2.Label { Layout.fillWidth: true; elide: Text.ElideMiddle; text: pendingRow.modelData.path; font.bold: true }
                            QQC2.Label {
                                Layout.fillWidth: true
                                wrapMode: Text.Wrap
                                color: Kirigami.Theme.neutralTextColor
                                text: L.t("Shared from another program (such as Dolphin). It isn't shared yet: it waits for your permission.")
                            }
                        }
                        QQC2.Button {
                            enabled: !sharing.busy
                            text: L.t("Allow")
                            icon.name: "dialog-ok"
                            onClicked: sharing.approveShare(pendingRow.modelData.file)
                        }
                        QQC2.Button {
                            enabled: !sharing.busy
                            text: L.t("Don't share")
                            icon.name: "list-remove"
                            onClicked: sharing.removeShare(pendingRow.modelData.file)
                        }
                    }
                }

                Kirigami.InlineMessage {
                    Layout.fillWidth: true
                    visible: sharing.enabled && sharing.mixed
                    type: Kirigami.MessageType.Warning
                    text: L.tf("While a folder is shared without a password, other computers aren't asked for the password of your other shared folders. They get in only if they sign in with your user name ({user}) themselves; in Windows: Map network drive → Connect using different credentials.", { user: sharing.user })
                }

                QQC2.Button {
                    visible: sharing.enabled
                    enabled: !sharing.busy
                    icon.name: "list-add"
                    text: L.t("Add a share")
                    // on a public network it asks first (publicNetworkDialog)
                    onClicked: sharing.onPublic ? page.askPublic(sharing.publicNetwork.uuid, sharing.publicNetwork.name, true)
                                                : shareDialog.open()
                }
                Kirigami.InlineMessage {
                    Layout.fillWidth: true
                    visible: sharing.message !== ""
                    type: sharing.problem ? Kirigami.MessageType.Warning : Kirigami.MessageType.Information
                    text: sharing.message
                }

                // Home, private or public networks (as in Windows; file-sharing)
                ColumnLayout {
                    Layout.fillWidth: true
                    visible: sharing.enabled && sharing.networks.length > 0
                    spacing: Kirigami.Units.smallSpacing
                    Kirigami.Heading { level: 4; text: L.t("Networks") }
                    QQC2.Label {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        opacity: 0.8
                        text: L.t("At home, other computers see this computer and can open the shared folders. On a private network (a workplace), they can open them, but this computer doesn't show up by itself. On a public network (a café, a hotel), nothing is shared unless you allow it.")
                    }
                    Repeater {
                        model: sharing.networks
                        delegate: RowLayout {
                            id: networkRow
                            required property var modelData
                            Layout.fillWidth: true
                            spacing: Kirigami.Units.largeSpacing
                            Kirigami.Icon {
                                source: networkRow.modelData.wired ? "network-wired" : "network-wireless"
                                implicitWidth: Kirigami.Units.iconSizes.smallMedium
                                implicitHeight: implicitWidth
                            }
                            QQC2.Label {
                                Layout.fillWidth: true
                                elide: Text.ElideRight
                                font.bold: networkRow.modelData.connected
                                text: networkRow.modelData.connected
                                      ? L.tf("{name} (connected)", { name: networkRow.modelData.label })
                                      : networkRow.modelData.label
                            }
                            // not asked yet ("") counts as public; allowing sharing on a public one asks first
                            QQC2.ComboBox {
                                readonly property var kinds: ["home", "private", "public", "public-shared"]
                                enabled: !sharing.busy
                                model: [L.t("Home"), L.t("Private"), L.t("Public"), L.t("Public, sharing allowed")]
                                currentIndex: Math.max(0, kinds.indexOf(networkRow.modelData.kind || "public"))
                                onActivated: index => {
                                    if (kinds[index] === "public-shared")
                                        page.askPublic(networkRow.modelData.uuid, networkRow.modelData.label, false)
                                    else
                                        sharing.setNetworkKind(networkRow.modelData.uuid, kinds[index])
                                    // shows the stored kind until it really changes (the question may be cancelled)
                                    currentIndex = Qt.binding(() => Math.max(0, kinds.indexOf(networkRow.modelData.kind || "public")))
                                }
                            }
                        }
                    }
                }
            }
        }

        // Sharing on a public network: asked once per network, and it says that it is remembered and where to change it
        Kirigami.PromptDialog {
            id: publicNetworkDialog
            property string uuid: ""
            property string name: ""
            property bool thenAdd: false   // opened by "Add a share": the folder is chosen next
            title: L.t("You're on a public network")
            // own Label instead of subtitle: subtitle does not wrap, it makes the dialog as wide as the sentence
            QQC2.Label {
                Layout.preferredWidth: Kirigami.Units.gridUnit * 26
                wrapMode: Text.Wrap
                text: L.tf("{name} is a public network, for example in a café or a hotel. If you share folders here, everyone on this network can try to open them. From now on, sharing stays allowed on this network; you can change it any time in {where}.",
                                  { name: publicNetworkDialog.name,
                                    where: L.t("Sloth Center") + " → " + L.t("Disks") + " → " + L.t("Networks") })
            }
            standardButtons: Kirigami.Dialog.NoButton
            customFooterActions: [
                Kirigami.Action {
                    text: L.t("Share anyway")
                    icon.name: "folder-remote"
                    onTriggered: {
                        publicNetworkDialog.close()
                        // with a folder next: allowed together with the share, so the password is asked once
                        if (publicNetworkDialog.thenAdd) {
                            shareDialog.network = publicNetworkDialog.uuid
                            shareDialog.open()
                        } else {
                            sharing.setNetworkKind(publicNetworkDialog.uuid, "public-shared")
                        }
                    }
                },
                Kirigami.Action {
                    text: L.t("Cancel")
                    icon.name: "dialog-cancel"
                    onTriggered: publicNetworkDialog.close()
                }
            ]
        }

        Kirigami.Dialog {
            id: shareDialog
            padding: Kirigami.Units.largeSpacing
            title: L.t("Share a folder")
            preferredWidth: Kirigami.Units.gridUnit * 30
            standardButtons: Kirigami.Dialog.NoButton
            property string selectedPath: ""
            property var selectedGroups: ({})
            property string network: ""   // the public network to allow sharing on together with this share
            onClosed: network = ""
            onOpened: {
                selectedPath = ""
                selectedGroups = ({})
                sharePassword.text = ""
                shareGuests.checked = false
                shareWrite.checked = false
            }
            customFooterActions: [
                Kirigami.Action {
                    text: L.t("Share a folder")
                    icon.name: "folder-remote"
                    enabled: !sharing.busy && shareDialog.selectedPath !== ""
                             && (shareGuests.checked || sharing.hasPassword || sharePassword.text !== "")
                    onTriggered: {
                        var groups = []
                        for (var i = 0; i < sharing.groups.length; ++i) {
                            var group = sharing.groups[i]
                            if (shareDialog.selectedGroups[group.gid]) groups.push(group.gid)
                        }
                        sharing.addShare(shareDialog.selectedPath, shareWrite.checked, shareGuests.checked,
                                         shareGuests.checked ? "" : sharePassword.text, groups, shareDialog.network)
                        shareDialog.close()
                    }
                },
                Kirigami.Action {
                    text: L.t("Cancel")
                    icon.name: "dialog-cancel"
                    onTriggered: shareDialog.close()
                }
            ]

            ColumnLayout {
                spacing: Kirigami.Units.largeSpacing

                QQC2.Button {
                    Layout.fillWidth: true
                    icon.name: "folder-open"
                    text: shareDialog.selectedPath || L.t("Choose a folder to share…")
                    onClicked: pickShareFolder.open()
                }
                QQC2.CheckBox {
                    id: shareGuests
                    text: L.t("Without a password (anyone on your home network)")
                    onToggled: if (checked) shareDialog.selectedGroups = ({})
                }
                QQC2.Label {
                    Layout.fillWidth: true
                    visible: shareGuests.checked
                    wrapMode: Text.Wrap
                    opacity: 0.7
                    text: L.t("Newer Windows 11 computers don't open folders shared without a password. With a password, it works everywhere.")
                }
                QQC2.CheckBox {
                    id: shareWrite
                    text: L.t("Others can change files too")
                }
                PasswordInput {
                    id: sharePassword
                    Layout.fillWidth: true
                    visible: !shareGuests.checked
                    placeholderText: L.t("Password for other computers")
                }
                QQC2.Label {
                    Layout.fillWidth: true
                    visible: !shareGuests.checked
                    wrapMode: Text.Wrap
                    opacity: 0.7
                    text: L.tf("Other computers sign in with your user name ({user}) and this password.", { user: sharing.user })
                          + (sharing.hasPassword ? " " + L.t("Leave it empty to keep the current password.") : "")
                }
                QQC2.Label {
                    Layout.fillWidth: true
                    text: L.t("Groups with access")
                    font.bold: true
                }
                QQC2.Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    opacity: 0.7
                    text: L.t("Members need a Samba account and permission to open the folder.")
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    enabled: !shareGuests.checked
                    Repeater {
                        model: sharing.groups
                        delegate: QQC2.CheckBox {
                            required property var modelData
                            text: modelData.name
                            checked: shareDialog.selectedGroups[modelData.gid] === true
                            onToggled: {
                                var next = Object.assign({}, shareDialog.selectedGroups)
                                if (checked) next[modelData.gid] = true
                                else delete next[modelData.gid]
                                shareDialog.selectedGroups = next
                            }
                        }
                    }
                }
                FolderDialog {
                    id: pickShareFolder
                    title: L.t("Choose a folder to share…")
                    onAccepted: {
                        shareDialog.selectedPath = selectedFolder.toString()
                    }
                }
            }
        }

        // --- Deleting unneeded files: measured first, reviewed item by item (cleanup.py) -----
        Kirigami.AbstractCard {
            id: cleanupCard
            Layout.fillWidth: true
            contentItem: ColumnLayout {
                spacing: Kirigami.Units.largeSpacing
                RowLayout {
                    Layout.fillWidth: true
                    spacing: Kirigami.Units.largeSpacing
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: Kirigami.Units.smallSpacing
                        Kirigami.Heading { level: 3; text: L.t("Delete unneeded files") }
                        QQC2.Label {
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            opacity: 0.8
                            text: disks.scanning ? L.t("Looking for unneeded files…")
                                  : disks.cleanupItems.length > 0 ? L.t("Choose what to delete. Your own files are only deleted if you tick them.")
                                  : disks.cleanupText !== "" ? disks.cleanupText
                                  : L.t("Shows what could be deleted and how much space it frees, before anything is deleted. Your files, the previous system version and the kept ones aren't touched.")
                        }
                    }
                    QQC2.BusyIndicator {
                        visible: disks.busy || disks.scanning
                        running: visible
                    }
                    QQC2.Button {
                        visible: disks.cleanupItems.length === 0
                        enabled: !disks.busy && !disks.scanning
                        icon.name: "edit-clear-all"
                        text: L.t("Clean up…")
                        onClicked: disks.scanCleanup()
                    }
                }

                // The items to review, with their size; the ticked ones are deleted
                Repeater {
                    model: disks.cleanupItems
                    delegate: RowLayout {
                        id: itemRow
                        required property var modelData
                        Layout.fillWidth: true
                        spacing: Kirigami.Units.largeSpacing
                        QQC2.CheckBox {
                            Layout.alignment: Qt.AlignTop
                            checked: itemRow.modelData.selected
                            Accessible.name: itemRow.modelData.name
                            onToggled: disks.setCleanupSelected(itemRow.modelData.id, checked)
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 0
                            QQC2.Label { Layout.fillWidth: true; wrapMode: Text.Wrap; text: itemRow.modelData.name; font.bold: true }
                            QQC2.Label {
                                Layout.fillWidth: true
                                wrapMode: Text.Wrap
                                opacity: 0.7
                                text: itemRow.modelData.description
                            }
                        }
                        QQC2.Label {
                            Layout.alignment: Qt.AlignTop
                            text: itemRow.modelData.size
                        }
                    }
                }
                RowLayout {
                    visible: disks.cleanupItems.length > 0
                    spacing: Kirigami.Units.largeSpacing
                    QQC2.Button {
                        highlighted: true
                        enabled: disks.cleanupItems.some(i => i.selected)
                        icon.name: "edit-delete"
                        text: disks.selectedSize !== "" ? L.tf("Delete the selected ones ({size})", { size: disks.selectedSize })
                                                         : L.t("Delete the selected ones")
                        onClicked: disks.cleanupSelected()
                    }
                    QQC2.Button {
                        text: L.t("Cancel")
                        icon.name: "dialog-cancel"
                        onClicked: disks.cancelCleanup()
                    }
                }
            }
        }

        // --- Bringing files over from Windows or another Linux (only if there is such a partition) --------------
        Kirigami.AbstractCard {
            Layout.fillWidth: true
            visible: disks.hasWindows
            contentItem: RowLayout {
                spacing: Kirigami.Units.largeSpacing
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: Kirigami.Units.smallSpacing
                    Kirigami.Heading {
                        level: 3
                        text: disks.importKind === "linux" ? L.t("Bring files over from your other Linux")
                                                           : L.t("Bring files over from Windows")
                    }
                    QQC2.Label {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        opacity: 0.8
                        text: disks.importKind === "linux"
                              ? L.t("Copies the Desktop, Documents, Pictures and your other personal folders, plus browser bookmarks, from the other Linux on this computer. It isn't touched, it's only read.")
                              : L.t("Copies the Desktop, Documents, Pictures and your other personal folders, plus browser bookmarks, from the Windows on this computer. Windows itself isn't touched, it's only read.")
                    }
                }
                QQC2.Button {
                    icon.name: "folder-download"
                    text: L.t("Bring over…")
                    onClicked: disks.importFromWindows()
                }
            }
        }
    }
}
