// Updates and rollback. Only a human-language status and a progress bar,
// never terminal output. The data comes from the Python side's `updates` object.
import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Kirigami.ScrollablePage {
    id: page
    title: L.t("Updates")

    // KDE's update settings (how often apps are checked, notifications) inside Sloth Center (kde_settings.py)
    actions: [
        Kirigami.Action {
            text: L.t("More update settings")
            icon.name: "configure"
            onTriggered: kde.open("kcm_updates")
        }
    ]

    ColumnLayout {
        spacing: Kirigami.Units.largeSpacing * 2

        Kirigami.InlineMessage {
            Layout.fillWidth: true
            type: Kirigami.MessageType.Error
            visible: updates.unavailableText !== ""
            text: updates.unavailableText
        }

        Kirigami.InlineMessage {
            Layout.fillWidth: true
            type: Kirigami.MessageType.Error
            visible: updates.errorText !== ""
            text: updates.errorText
            showCloseButton: true
            actions: Kirigami.Action {
                visible: updates.canRetry
                icon.name: "view-refresh"
                text: L.t("Try again")
                onTriggered: updates.retry()
            }
        }

        Kirigami.InlineMessage {
            Layout.fillWidth: true
            type: Kirigami.MessageType.Positive
            visible: updates.infoText !== "" && !updates.busy
            text: updates.infoText
        }

        // An earlier version was chosen: the automatic update waits, so it does not bring the newer one back
        Kirigami.InlineMessage {
            Layout.fillWidth: true
            type: Kirigami.MessageType.Information
            visible: updates.updatesPaused
            text: L.t("Automatic updates are paused because you chose an earlier version. They start again when you install an update yourself.")
            actions: [
                Kirigami.Action {
                    text: L.t("Resume automatic updates")
                    icon.name: "media-playback-start"
                    enabled: !updates.busy
                    onTriggered: updates.resumeUpdates()
                }
            ]
        }

        Kirigami.InlineMessage {
            Layout.fillWidth: true
            type: updates.signatureVerified ? Kirigami.MessageType.Positive : Kirigami.MessageType.Warning
            text: updates.signatureVerified
                  ? L.t("Verified updates ✓ – this system only accepts updates signed by Sloth OS.")
                  : L.t("Update signature checking is not enabled. This system may accept unsigned updates.")
        }

        // --- Main status ------------------------------------------------------
        Kirigami.AbstractCard {
            Layout.fillWidth: true
            contentItem: ColumnLayout {
                spacing: Kirigami.Units.largeSpacing

                RowLayout {
                    spacing: Kirigami.Units.largeSpacing * 2
                    Kirigami.Icon {
                        implicitWidth: Kirigami.Units.iconSizes.huge
                        implicitHeight: Kirigami.Units.iconSizes.huge
                        source: updates.busy ? "system-software-update"
                              : updates.needsReboot ? "system-reboot"
                              : updates.updateAvailable ? "update-high"
                              : "security-high"
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: Kirigami.Units.smallSpacing
                        Kirigami.Heading {
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            level: 2
                            text: updates.busy ? updates.statusText
                                : updates.needsReboot ? L.t("Restart needed")
                                : updates.updateAvailable ? L.t("A new update is available")
                                : L.t("Your system is up to date")
                        }
                        QQC2.Label {
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            opacity: 0.8
                            text: updates.needsReboot && !updates.busy
                                  ? L.tf("After a restart, this starts: {version}", { version: updates.pendingVersion })
                                  : updates.updateAvailable && !updates.busy && updates.downloadSize !== ""
                                  ? L.tf("Available version: {version} (download: {size})", { version: updates.availableVersion, size: updates.downloadSize })
                                  : updates.updateAvailable && !updates.busy
                                  ? L.tf("Available version: {version}", { version: updates.availableVersion })
                                  : L.tf("Current version: {version}", { version: updates.currentVersion || "–" })
                        }
                    }
                }

                // Progress bar: a percentage if we know it; otherwise a moving bar
                ColumnLayout {
                    Layout.fillWidth: true
                    visible: updates.busy
                    spacing: Kirigami.Units.smallSpacing
                    QQC2.ProgressBar {
                        Layout.fillWidth: true
                        from: 0
                        to: 100
                        value: Math.max(0, updates.progress)
                        indeterminate: updates.progress < 0
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        visible: updates.detailText !== "" || updates.progress >= 0
                        QQC2.Label {
                            Layout.fillWidth: true
                            opacity: 0.7
                            text: updates.detailText
                        }
                        QQC2.Label {
                            visible: updates.progress >= 0
                            opacity: 0.7
                            text: updates.progress + "%"
                        }
                    }
                }

                RowLayout {
                    spacing: Kirigami.Units.largeSpacing
                    QQC2.Button {
                        visible: !updates.busy && !updates.needsReboot && !updates.updateAvailable
                        enabled: updates.unavailableText === ""
                        icon.name: "view-refresh"
                        text: L.t("Check for updates")
                        onClicked: updates.checkForUpdates()
                    }
                    QQC2.Button {
                        visible: !updates.busy && !updates.needsReboot && updates.updateAvailable
                        icon.name: "download"
                        text: L.t("Install update")
                        onClicked: updates.installUpdate()
                    }
                    QQC2.Button {
                        id: restartButton
                        // The restart takes a few seconds to show; without feedback the button got clicked again and
                        // again (Reddit, 2026-10-30). If nothing happens in a minute, it can be clicked again.
                        property bool restarting: false
                        visible: !updates.busy && updates.needsReboot
                        enabled: !restarting
                        icon.name: "system-reboot"
                        text: restarting ? L.t("Restarting…") : L.t("Restart now")
                        onClicked: { restarting = true; restartReset.restart(); updates.reboot(); }
                        Timer { id: restartReset; interval: 60000; onTriggered: restartButton.restarting = false }
                    }
                    QQC2.BusyIndicator {
                        visible: restartButton.restarting && restartButton.visible
                        running: visible
                        Layout.preferredHeight: restartButton.height
                        Layout.preferredWidth: restartButton.height
                    }
                    QQC2.Button {
                        visible: updates.busy && (updates.mode === "check" || updates.mode === "upgrade")
                        icon.name: "dialog-cancel"
                        text: L.t("Cancel")
                        onClicked: updates.cancel()
                    }
                }

                QQC2.Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    opacity: 0.7
                    visible: !updates.busy
                    text: L.t("The update downloads the parts your system needs, so its size varies. Keep some free disk space for the download and the new system version. It is prepared in the background; you can keep working, and it takes effect after a restart.")
                }
            }
        }

        // --- What the running version brought (whats_new.py; the notification after an update opens this page) ---
        Kirigami.AbstractCard {
            Layout.fillWidth: true
            visible: updates.whatsNew.length > 0
            contentItem: ColumnLayout {
                spacing: Kirigami.Units.smallSpacing
                Kirigami.Heading {
                    level: 3
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    text: L.tf("What's new in Sloth OS {version}", { version: updates.runningVersion })
                }
                Repeater {
                    model: updates.whatsNew
                    delegate: QQC2.Label {
                        required property string modelData
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        text: "• " + modelData
                    }
                }
            }
        }

        // --- Apps: Discover and the automatic app updates ------------------------------------
        // This page updates the system; the apps (Flatpak) are updated in the background by a daily updater, by hand in
        // Discover; Discover does not show the system update (there are not two separate system updates)
        Kirigami.AbstractCard {
            Layout.fillWidth: true
            contentItem: RowLayout {
                spacing: Kirigami.Units.largeSpacing
                Kirigami.Icon {
                    source: "plasmadiscover"
                    implicitWidth: Kirigami.Units.iconSizes.medium
                    implicitHeight: Kirigami.Units.iconSizes.medium
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 0
                    Kirigami.Heading { level: 3; text: L.t("Apps"); Layout.fillWidth: true }
                    QQC2.Label {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        opacity: 0.7
                        text: L.t("Apps (the ones you installed in Welcome or Discover) update themselves once a day, unless you're on a mobile or other metered connection. Windows programs and game stores (such as Steam or Battle.net) update themselves.")
                    }
                }
                QQC2.Button {
                    text: L.t("Open in Discover")
                    icon.name: "plasmadiscover"
                    onClicked: updates.openDiscover()
                }
            }
        }

        // --- Windows programs: they update themselves; Sloth OS keeps their runtime fresh (winupdates.py) ---------
        Kirigami.AbstractCard {
            Layout.fillWidth: true
            visible: winUpdates.programs.length > 0
            contentItem: ColumnLayout {
                spacing: Kirigami.Units.smallSpacing
                RowLayout {
                    Layout.fillWidth: true
                    spacing: Kirigami.Units.largeSpacing
                    Kirigami.Icon {
                        source: "application-x-ms-dos-executable"
                        implicitWidth: Kirigami.Units.iconSizes.medium
                        implicitHeight: Kirigami.Units.iconSizes.medium
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 0
                        Kirigami.Heading { level: 3; text: L.t("Windows programs"); Layout.fillWidth: true }
                        QQC2.Label {
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            opacity: 0.7
                            text: L.tf("{programs}: they update themselves when you start them, as on Windows.",
                                       { programs: winUpdates.programs.join(", ") })
                        }
                        QQC2.Label {
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            opacity: 0.7
                            text: winUpdates.runtimeText
                        }
                    }
                    QQC2.Button {
                        text: L.t("Check now")
                        icon.name: "view-refresh"
                        enabled: !winUpdates.running
                        onClicked: winUpdates.checkNow()
                    }
                }
                Kirigami.InlineMessage {
                    Layout.fillWidth: true
                    visible: winUpdates.heldBack.length > 0
                    type: Kirigami.MessageType.Information
                    text: L.tf("Kept on the Windows runtime that works, because the newest one didn't start them: {programs}. Sloth OS tries again when a newer one comes.",
                               { programs: winUpdates.heldBack.join(", ") })
                }
            }
        }

        // --- The computer's firmware (BIOS/UEFI…) from the LVFS, through fwupd (firmware.py): only by hand ---
        Kirigami.AbstractCard {
            Layout.fillWidth: true
            visible: firmware.available
            contentItem: ColumnLayout {
                spacing: Kirigami.Units.largeSpacing
                RowLayout {
                    spacing: Kirigami.Units.largeSpacing
                    Kirigami.Icon {
                        source: "cpu"
                        implicitWidth: Kirigami.Units.iconSizes.medium
                        implicitHeight: Kirigami.Units.iconSizes.medium
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 0
                        Kirigami.Heading { level: 3; text: L.t("Computer firmware (BIOS)"); Layout.fillWidth: true }
                        QQC2.Label {
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            opacity: 0.7
                            text: L.t("Updates for the computer's BIOS and for some devices (disks, docks), signed by their makers. They never install by themselves: only when you press Install.")
                        }
                    }
                    QQC2.Button {
                        text: L.t("Check")
                        icon.name: "view-refresh"
                        enabled: firmware.state !== "checking" && firmware.state !== "installing"
                        onClicked: firmware.check()
                    }
                }
                RowLayout {
                    visible: firmware.state === "checking" || firmware.state === "installing"
                    QQC2.BusyIndicator { running: parent.visible }
                    QQC2.Label {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        text: firmware.state === "checking" ? L.t("Looking for firmware updates…")
                              : L.t("Installing the firmware update… Don't turn the computer off.")
                    }
                }
                Kirigami.InlineMessage {
                    Layout.fillWidth: true
                    visible: firmware.message !== ""
                    type: firmware.state === "failed" ? Kirigami.MessageType.Error
                          : firmware.state === "restart" ? Kirigami.MessageType.Warning
                          : Kirigami.MessageType.Positive
                    text: firmware.message
                    actions: [
                        Kirigami.Action {
                            visible: firmware.state === "restart"
                            text: L.t("Restart now")
                            icon.name: "system-reboot"
                            onTriggered: updates.reboot()
                        }
                    ]
                }
                Repeater {
                    model: firmware.state === "ready" ? firmware.updates : []
                    delegate: ColumnLayout {
                        required property var modelData
                        Layout.fillWidth: true
                        spacing: Kirigami.Units.smallSpacing
                        Kirigami.Separator { Layout.fillWidth: true }
                        RowLayout {
                            Layout.fillWidth: true
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 0
                                QQC2.Label {
                                    Layout.fillWidth: true
                                    wrapMode: Text.Wrap
                                    font.bold: true
                                    text: modelData.name + (modelData.vendor ? " (" + modelData.vendor + ")" : "")
                                }
                                QQC2.Label {
                                    Layout.fillWidth: true
                                    wrapMode: Text.Wrap
                                    text: L.tf("Version {current} → {version}", { current: modelData.current, version: modelData.version })
                                          + (modelData.urgent ? " – " + L.t("an important fix") : "")
                                }
                            }
                            QQC2.Button {
                                text: L.t("Install")
                                icon.name: "install"
                                enabled: modelData.blockers.length === 0
                                onClicked: {
                                    fwConfirm.device = modelData
                                    fwConfirm.keyOk = false
                                    fwConfirm.open()
                                }
                            }
                        }
                        QQC2.Label {
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            opacity: 0.7
                            visible: text !== ""
                            text: modelData.notes || modelData.summary
                            maximumLineCount: 6
                            elide: Text.ElideRight
                        }
                        Kirigami.InlineMessage {
                            Layout.fillWidth: true
                            visible: modelData.blockers.length > 0
                            type: Kirigami.MessageType.Warning
                            text: modelData.blockers.join(" ")
                        }
                    }
                }
            }
        }

        // --- When the automatic system update downloads (rpm-ostreed-automatic.timer, sloth-helper update-time) ---
        Kirigami.AbstractCard {
            Layout.fillWidth: true
            visible: updates.updateHour >= 0
            contentItem: RowLayout {
                spacing: Kirigami.Units.largeSpacing
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 0
                    Kirigami.Heading { level: 3; text: L.t("When system updates download"); Layout.fillWidth: true }
                    QQC2.Label {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        opacity: 0.7
                        text: L.t("Every day at this time, or when you next turn the computer on if it was off then. Never on a mobile or other metered connection.")
                    }
                }
                QQC2.ComboBox {
                    // a list, not a spin box: every change asks for administrator approval once
                    Accessible.name: L.t("When system updates download")
                    model: Array.from({ length: 24 }, (_, h) => (h < 10 ? "0" : "") + h + ":00")
                    currentIndex: Math.max(0, updates.updateHour)
                    onActivated: index => {
                        if (index !== updates.updateHour)
                            updates.setUpdateHour(index)
                        // shows what is really set (also if the password prompt was cancelled)
                        currentIndex = Qt.binding(() => Math.max(0, updates.updateHour))
                    }
                }
            }
        }

        // --- Quiet hours: no notification asks for a restart then (sloth_common.quiet_hours) ---
        Kirigami.AbstractCard {
            Layout.fillWidth: true
            contentItem: ColumnLayout {
                spacing: Kirigami.Units.smallSpacing
                RowLayout {
                    Layout.fillWidth: true
                    spacing: Kirigami.Units.largeSpacing
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 0
                        Kirigami.Heading { level: 3; text: L.t("Quiet hours"); Layout.fillWidth: true }
                        QQC2.Label {
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            opacity: 0.7
                            text: L.t("In this part of the day no notification asks you to restart, for example while you play in the evening. It comes when the quiet hours end; nothing restarts by itself.")
                        }
                    }
                    QQC2.Switch {
                        id: quietSwitch
                        Accessible.name: L.t("Quiet hours")
                        checked: updates.quietHours.enabled
                        onToggled: updates.setQuietHours(checked, quietStart.value, quietEnd.value)
                    }
                }
                RowLayout {
                    id: quietTimes
                    enabled: quietSwitch.checked
                    spacing: Kirigami.Units.largeSpacing
                    // the times are minutes after midnight: the arrows step 15 minutes, any time can be typed
                    function clockText(v) {
                        const h = Math.floor(v / 60), m = v % 60
                        return (h < 10 ? "0" : "") + h + ":" + (m < 10 ? "0" : "") + m
                    }
                    function clockValue(text, fallback) {
                        // "21:30", "21.30", "2130" or "21"
                        const t = text.trim().match(/^(\d{1,2})(?:[:.]?(\d{2}))?$/)
                        if (!t || Number(t[1]) > 23 || Number(t[2] || 0) > 59)
                            return fallback
                        return Number(t[1]) * 60 + Number(t[2] || 0)
                    }
                    QQC2.Label { text: L.t("From") }
                    QQC2.SpinBox {
                        id: quietStart
                        from: 0; to: 24 * 60 - 1; stepSize: 15; wrap: true; editable: true
                        value: updates.quietHours.start
                        textFromValue: (v, locale) => quietTimes.clockText(v)
                        valueFromText: (text, locale) => quietTimes.clockValue(text, value)
                        validator: RegularExpressionValidator { regularExpression: /^\d{0,2}[:.]?\d{0,2}$/ }
                        onValueModified: updates.setQuietHours(quietSwitch.checked, value, quietEnd.value)
                    }
                    QQC2.Label { text: L.t("to") }
                    QQC2.SpinBox {
                        id: quietEnd
                        from: 0; to: 24 * 60 - 1; stepSize: 15; wrap: true; editable: true
                        value: updates.quietHours.end
                        textFromValue: (v, locale) => quietTimes.clockText(v)
                        valueFromText: (text, locale) => quietTimes.clockValue(text, value)
                        validator: RegularExpressionValidator { regularExpression: /^\d{0,2}[:.]?\d{0,2}$/ }
                        onValueModified: updates.setQuietHours(quietSwitch.checked, quietStart.value, value)
                    }
                }
            }
        }

        // --- Keeping a version ---------------------------------------------------
        Kirigami.AbstractCard {
            Layout.fillWidth: true
            contentItem: RowLayout {
                spacing: Kirigami.Units.largeSpacing
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: Kirigami.Units.smallSpacing
                    Kirigami.Heading { level: 3; text: L.t("Keep the current version") }
                    QQC2.Label {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        opacity: 0.8
                        text: L.t("If everything works well now, you can mark this version. Later updates won't delete it, so if a newer version has problems, you can always go back to this one.")
                    }
                }
                QQC2.Switch {
                    checked: updates.pinned
                    enabled: updates.canPin
                    onToggled: updates.setPinned(checked)
                }
            }
        }

        // --- Rollback -----------------------------------------------------
        Kirigami.AbstractCard {
            Layout.fillWidth: true
            contentItem: ColumnLayout {
                spacing: Kirigami.Units.largeSpacing
                Kirigami.Heading {
                    level: 3
                    text: L.t("Roll back to the previous version")
                }
                QQC2.Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    text: updates.rollbackVersion !== ""
                          ? L.tf("If something hasn't worked right since the last update, you can go back to the previous version ({version}). Your files and settings are kept.", { version: updates.rollbackVersion })
                          : L.t("There's no earlier version to go back to yet.")
                }
                QQC2.Button {
                    enabled: updates.canRollback
                    icon.name: "edit-undo"
                    text: L.t("Back to the previous version")
                    onClicked: confirmRollback.open()
                }
            }
        }

        // --- Every version on the machine ----------------------------------------------
        Kirigami.AbstractCard {
            Layout.fillWidth: true
            visible: updates.versions.length > 1
            contentItem: ColumnLayout {
                spacing: Kirigami.Units.largeSpacing
                Kirigami.Heading { level: 3; text: L.t("Versions on this computer") }
                QQC2.Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    opacity: 0.8
                    text: L.t("These system versions are on the computer now. You can start any of them at the next restart, without downloading anything. Updates do not delete the kept ones.")
                }
                Repeater {
                    model: updates.versions
                    delegate: RowLayout {
                        id: verRow
                        required property var modelData
                        Layout.fillWidth: true
                        spacing: Kirigami.Units.largeSpacing
                        Kirigami.Icon {
                            source: verRow.modelData.booted ? "emblem-default" : "system-software-update"
                            implicitWidth: Kirigami.Units.iconSizes.smallMedium
                            implicitHeight: Kirigami.Units.iconSizes.smallMedium
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 0
                            QQC2.Label { Layout.fillWidth: true; elide: Text.ElideRight; text: verRow.modelData.name }
                            QQC2.Label {
                                Layout.fillWidth: true
                                elide: Text.ElideRight
                                opacity: 0.7
                                font: Kirigami.Theme.smallFont
                                text: [verRow.modelData.booted ? L.t("running now") : "",
                                       verRow.modelData.next ? L.t("starts next time") : "",
                                       verRow.modelData.pinned ? L.t("kept") : ""].filter(x => x).join(" · ")
                            }
                        }
                        QQC2.Button {
                            visible: !verRow.modelData.next
                            enabled: !updates.busy
                            icon.name: "system-reboot"
                            text: L.t("Start this one next time")
                            onClicked: updates.bootVersion(verRow.modelData.index)
                        }
                        QQC2.CheckBox {
                            text: L.t("Keep")
                            checked: verRow.modelData.pinned
                            enabled: !updates.busy
                            onToggled: updates.setVersionPinned(verRow.modelData.index, checked)
                        }
                    }
                }
            }
        }

        // --- Restore points (restore_ui.py, restore_points.py) ---------------------------------------
        Kirigami.AbstractCard {
            Layout.fillWidth: true
            contentItem: ColumnLayout {
                spacing: Kirigami.Units.largeSpacing
                Kirigami.Heading { level: 3; text: L.t("Restore points") }
                QQC2.Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    opacity: 0.8
                    text: L.t("Before a bigger change (a graphics driver, a kernel parameter, system packages, settings from a file, the taskbar layout) Sloth OS keeps the system version and the settings as they were. Going back brings both back; your files stay as they are. Restore points are kept for 30 days.")
                }
                Repeater {
                    model: restorePoints.points
                    delegate: RowLayout {
                        id: pointRow
                        required property var modelData
                        Layout.fillWidth: true
                        spacing: Kirigami.Units.largeSpacing
                        Kirigami.Icon {
                            source: "document-revert"
                            implicitWidth: Kirigami.Units.iconSizes.smallMedium
                            implicitHeight: Kirigami.Units.iconSizes.smallMedium
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 0
                            QQC2.Label {
                                Layout.fillWidth: true
                                elide: Text.ElideRight
                                text: pointRow.modelData.title + " · " + pointRow.modelData.dateText
                            }
                            QQC2.Label {
                                Layout.fillWidth: true
                                elide: Text.ElideRight
                                opacity: 0.7
                                font: Kirigami.Theme.smallFont
                                text: pointRow.modelData.id === restorePoints.pendingId
                                      ? L.t("Comes back at the next restart")
                                      : pointRow.modelData.detail
                            }
                        }
                        QQC2.Button {
                            enabled: !restorePoints.busy && pointRow.modelData.canGoBack
                            icon.name: "edit-undo"
                            text: L.t("Go back to this point")
                            onClicked: {
                                confirmPoint.pointId = pointRow.modelData.id
                                confirmPoint.pointTitle = pointRow.modelData.title + " · " + pointRow.modelData.dateText
                                confirmPoint.open()
                            }
                        }
                        QQC2.ToolButton {
                            enabled: !restorePoints.busy
                            icon.name: "edit-delete"
                            onClicked: restorePoints.remove(pointRow.modelData.id)
                            Accessible.name: L.t("Delete")
                            QQC2.ToolTip.text: L.t("Delete")
                            QQC2.ToolTip.visible: hovered
                        }
                    }
                }
                Kirigami.InlineMessage {
                    Layout.fillWidth: true
                    visible: restorePoints.infoText !== "" || restorePoints.errorText !== ""
                    type: restorePoints.errorText !== "" ? Kirigami.MessageType.Warning : Kirigami.MessageType.Positive
                    text: restorePoints.errorText !== "" ? restorePoints.errorText : restorePoints.infoText
                    actions: [
                        Kirigami.Action {
                            visible: restorePoints.needsRestart
                            icon.name: "system-reboot"
                            text: L.t("Restart now")
                            onTriggered: updates.reboot()
                        }
                    ]
                }
                RowLayout {
                    spacing: Kirigami.Units.largeSpacing
                    QQC2.Button {
                        enabled: !restorePoints.busy
                        icon.name: "list-add"
                        text: L.t("Create a restore point")
                        onClicked: restorePoints.createNow()
                    }
                    QQC2.BusyIndicator {
                        visible: restorePoints.busy
                        running: visible
                        implicitHeight: Kirigami.Units.iconSizes.medium
                    }
                }
            }
        }
    }

    Kirigami.PromptDialog {
        id: confirmPoint
        property string pointId: ""
        property string pointTitle: ""
        title: L.t("Go back to this restore point?")
        subtitle: L.tf("{point}. After a restart the computer starts with the system version and the settings it had then. Your files (documents, pictures, downloads) stay as they are, and the settings in use now are kept aside.", { point: confirmPoint.pointTitle })
        standardButtons: Kirigami.Dialog.NoButton
        customFooterActions: [
            Kirigami.Action {
                text: L.t("Go back")
                icon.name: "edit-undo"
                onTriggered: { restorePoints.goBack(confirmPoint.pointId); confirmPoint.close() }
            },
            Kirigami.Action {
                text: L.t("Cancel")
                icon.name: "dialog-cancel"
                onTriggered: confirmPoint.close()
            }
        ]
    }

    // Installing on a mobile or other metered connection: ask first (the download can cost money)
    Connections {
        target: updates
        function onChanged() {
            if (updates.meteredWarning && !confirmMetered.opened)
                confirmMetered.open()
            else if (!updates.meteredWarning && confirmMetered.opened)
                confirmMetered.close()
        }
    }

    Kirigami.PromptDialog {
        id: confirmMetered
        title: L.t("Download on a metered connection?")
        subtitle: updates.downloadSize !== ""
                  ? L.tf("You're on a mobile or other metered connection, and this update downloads about {size}. That can use up your data plan. You can also wait for Wi-Fi or a cable connection: the update then downloads by itself.", { size: updates.downloadSize })
                  : L.t("You're on a mobile or other metered connection, and a system update usually downloads several gigabytes. That can use up your data plan. You can also wait for Wi-Fi or a cable connection: the update then downloads by itself.")
        standardButtons: Kirigami.Dialog.NoButton
        // closed with Esc or the X too
        onClosed: if (updates.meteredWarning) updates.dismissMeteredWarning()
        customFooterActions: [
            Kirigami.Action {
                text: L.t("Download anyway")
                icon.name: "download"
                onTriggered: updates.installUpdateAnyway()
            },
            Kirigami.Action {
                text: L.t("Later")
                icon.name: "dialog-cancel"
                onTriggered: updates.dismissMeteredWarning()
            }
        ]
    }

    Kirigami.PromptDialog {
        id: fwConfirm
        property var device: ({})
        property bool keyOk: false
        title: L.t("Install the firmware update?")
        subtitle: fwConfirm.device.reboot
                  ? L.t("The update is written at the next restart. It can take a few minutes, the screen may go dark and the computer may restart more than once. Don't turn it off and keep it plugged in until Sloth OS starts again.")
                  : L.t("It takes a few minutes. Don't turn the computer off and don't unplug the device until it's done.")
        standardButtons: Kirigami.Dialog.NoButton
        ColumnLayout {
            Kirigami.InlineMessage {
                Layout.fillWidth: true
                visible: fwConfirm.device.recoveryKey === true
                type: Kirigami.MessageType.Warning
                text: L.t("Windows on this computer uses BitLocker. After a BIOS update, Windows may ask once for its BitLocker recovery key. Find it before you continue: it is in your Microsoft account (aka.ms/myrecoverykey), or wherever you saved it.")
            }
            QQC2.CheckBox {
                visible: fwConfirm.device.recoveryKey === true
                text: L.t("I have the recovery key")
                checked: fwConfirm.keyOk
                onToggled: fwConfirm.keyOk = checked
            }
        }
        customFooterActions: [
            Kirigami.Action {
                text: L.t("Install")
                icon.name: "install"
                enabled: fwConfirm.device.recoveryKey !== true || fwConfirm.keyOk
                onTriggered: { fwConfirm.close(); firmware.install(fwConfirm.device.id) }
            },
            Kirigami.Action {
                text: L.t("Cancel")
                icon.name: "dialog-cancel"
                onTriggered: fwConfirm.close()
            }
        ]
    }

    Kirigami.PromptDialog {
        id: confirmRollback
        title: L.t("Go back to the previous version?")
        subtitle: L.tf("After a restart, the previous version ({version}) starts. Your files and settings are kept, and you can update again later.", { version: updates.rollbackVersion })
        standardButtons: Kirigami.Dialog.NoButton
        customFooterActions: [
            Kirigami.Action {
                text: L.t("Go back")
                icon.name: "edit-undo"
                onTriggered: { confirmRollback.close(); updates.rollback(); }
            },
            Kirigami.Action {
                text: L.t("Cancel")
                icon.name: "dialog-cancel"
                onTriggered: confirmRollback.close()
            }
        ]
    }
}
