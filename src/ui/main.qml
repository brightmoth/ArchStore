import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs

ApplicationWindow {
    id: root
    width: 1440
    height: 900
    minimumWidth: 900
    minimumHeight: 600
    visible: true
    title: "ArchStore"

    property string currentPage: "Home"
    property var searchResults: []
    property var installedResults: []
    property var categoryResults: []
    property var updateResults: []
    property var filteredUpdateResults: []
    property string updateSourceFilter: "All"
    property var favouriteResults: []
    property var operationHistory: []
    property var recentSearches: []
    property var recentViews: []
    property var alternativeResults: []
    property var maintenanceData: ({})
    property var orphanResults: []
    property var cacheData: ({})
    property string pacmanLogText: ""
    property string pkgbuildText: ""
    property var collectionResults: []
    property var snapshotData: ({})
    property var mirrorData: ({})
    property var packageHistoryResults: []
    property int cardWidth: ArchStore.initialConfig.density === "compact" ? 260 : 300
    property string accentColor:
        ArchStore.initialConfig.accent === "purple" ? "#7e57c2" :
        ArchStore.initialConfig.accent === "green" ? "#2e7d32" :
        ArchStore.initialConfig.accent === "orange" ? "#ef6c00" : "#1793d1"
    property var detailData: ({})
    property bool searchLoading: false
    property bool operationRunning: false
    property string operationStatus: ""
    property string operationOutput: ""
    property string previewAction: ""
    property string previewName: ""
    property string previewChanges: ""

    onClosing: function(close) {
        if (root.operationRunning) {
            close.accepted = false
            errorDialog.text =
                "A package operation is running. Wait for Pacman to finish before closing ArchStore."
            errorDialog.open()
        }
    }

    color: darkTheme.checked ? "#171b21" : "#f7f8fa"

    Component.onCompleted: {
        ArchStore.loadInstalled()
    }

    Connections {
        target: ArchStore
        function onSearchResults(packages, warning) {
            root.searchResults = packages
            root.searchLoading = false
            searchStatus.text = warning || (packages.length + " results")
        }
        function onInstalledResults(packages) {
            root.installedResults = packages
        }
        function onFavouritesReady(packages) {
            root.favouriteResults = packages
        }
        function onOperationHistoryReady(history) {
            root.operationHistory = history
        }
        function onSearchHistoryReady(history) {
            root.recentSearches = history
        }
        function onRecentViewsReady(viewed) {
            root.recentViews = viewed
        }
        function onAlternativesReady(packages) {
            root.alternativeResults = packages
        }
        function onMaintenanceReady(data) {
            root.maintenanceData = data
        }
        function onOrphansReady(packages) {
            root.orphanResults = packages
        }
        function onCacheReady(data) {
            root.cacheData = data
        }
        function onPacmanLogReady(text) {
            root.pacmanLogText = text
        }
        function onPkgbuildReady(text) {
            root.pkgbuildText = text
            pkgbuildDialog.open()
        }
        function onCollectionsReady(collections) {
            root.collectionResults = collections
        }
        function onSnapshotStatusReady(status) {
            root.snapshotData = status
        }
        function onMirrorStatusReady(status) {
            root.mirrorData = status
        }
        function onPackageHistoryReady(history) {
            root.packageHistoryResults = history
        }
        function onCategoryResults(packages) {
            root.categoryResults = packages
        }
        function onDetailReady(info) {
            root.detailData = info
            root.currentPage = "Details"
            ArchStore.loadAlternatives(info.Name || "")
        }
        function onUpdatesReady(packages, warning) {
            root.updateResults = packages
            root.filteredUpdateResults = packages
            filterUpdates()
            updateStatus.text = warning || (packages.length + " updates available")
        }
        function onPreviewReady(action, name, changes) {
            root.previewAction = action
            root.previewName = name
            root.previewChanges = changes
            confirmDialog.open()
        }
        function onOperationStarted(status) {
            root.operationRunning = true
            root.operationStatus = status
            root.operationOutput = ""
            root.currentPage = "Activity"
        }
        function onOperationOutput(output) {
            if (output.length)
                root.operationOutput += output + "\n"
        }
        function onOperationFinished(status, code) {
            root.operationRunning = false
            root.operationStatus = status + (code === 0 ? " completed." : " failed.")
        }
        function onErrorRaised(message) {
            errorDialog.text = message
            errorDialog.open()
        }
    }

    Shortcut {
        sequence: "Ctrl+K"
        context: Qt.ApplicationShortcut
        onActivated: {
            root.currentPage = "Discover"
            globalSearch.forceActiveFocus()
        }
    }
    Shortcut {
        sequence: "/"
        context: Qt.ApplicationShortcut
        onActivated: {
            root.currentPage = "Discover"
            globalSearch.forceActiveFocus()
        }
    }
    Shortcut {
        sequence: "Ctrl+1"
        onActivated: root.currentPage = "Home"
    }
    Shortcut {
        sequence: "Ctrl+2"
        onActivated: root.currentPage = "Discover"
    }
    Shortcut {
        sequence: "Ctrl+3"
        onActivated: root.currentPage = "Installed"
    }
    Shortcut {
        sequence: "Ctrl+4"
        onActivated: root.currentPage = "Updates"
    }
    Shortcut {
        sequence: "Ctrl+,"
        onActivated: root.currentPage = "Settings"
    }
    Shortcut {
        sequence: "Escape"
        onActivated: {
            if (confirmDialog.visible)
                confirmDialog.close()
            else if (errorDialog.visible)
                errorDialog.close()
            else if (root.currentPage === "Details")
                root.currentPage = "Discover"
        }
    }

    RowLayout {
        anchors.fill: parent
        spacing: 0

        Rectangle {
            Layout.fillHeight: true
            Layout.preferredWidth: 210
            color: darkTheme.checked ? "#20262e" : "#ffffff"
            border.width: 1
            border.color: darkTheme.checked ? "#343d49" : "#dfe4ea"

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 14
                spacing: 4

                Text {
                    text: "ArchStore"
                    font.pixelSize: 20
                    font.bold: true
                    color: darkTheme.checked ? "#e6eaf0" : "#1c232b"
                    Layout.bottomMargin: 18
                }

                Text {
                    text: "MAIN"
                    font.pixelSize: 11
                    font.bold: true
                    color: darkTheme.checked ? "#8e99a8" : "#738091"
                    Layout.leftMargin: 8
                    Layout.bottomMargin: 4
                }

                Repeater {
                    model: ["Home", "Discover", "Categories"]
                    delegate: navButton
                }

                Text {
                    text: "LIBRARY"
                    font.pixelSize: 11
                    font.bold: true
                    color: darkTheme.checked ? "#8e99a8" : "#738091"
                    Layout.leftMargin: 8
                    Layout.topMargin: 16
                    Layout.bottomMargin: 4
                }

                Repeater {
                    model: ["Installed", "Saved", "Updates", "Activity", "Maintenance"]
                    delegate: navButton
                }

                Item { Layout.fillHeight: true }

                Text {
                    text: "APPLICATION"
                    font.pixelSize: 11
                    font.bold: true
                    color: darkTheme.checked ? "#8e99a8" : "#738091"
                    Layout.leftMargin: 8
                    Layout.bottomMargin: 4
                }

                Repeater {
                    model: ["Settings", "About"]
                    delegate: navButton
                }
            }
        }

        Component {
            id: navButton
            ItemDelegate {
                required property string modelData
                Layout.fillWidth: true
                Layout.preferredHeight: 42
                text: modelData
                highlighted: root.currentPage === modelData
                onClicked: {
                    root.currentPage = modelData
                    if (modelData === "Discover" && root.searchResults.length === 0)
                        ArchStore.loadDiscover()
                    if (modelData === "Updates")
                        ArchStore.loadUpdates(false)
                    if (modelData === "Installed")
                        ArchStore.loadInstalled()
                    if (modelData === "Categories")
                        ArchStore.loadCategory(categoryName.currentValue)
                    if (modelData === "Saved")
                        ArchStore.loadFavourites()
                    if (modelData === "Activity") {
                        ArchStore.loadOperationHistory()
                        ArchStore.loadPackageHistory()
                    }
                    if (modelData === "Maintenance") {
                        ArchStore.loadMaintenance()
                        ArchStore.loadOrphans()
                        ArchStore.loadCacheInfo()
                        ArchStore.loadPacmanLog()
                        ArchStore.loadSnapshotStatus()
                        ArchStore.loadMirrorStatus()
                        ArchStore.loadSnapshotStatus()
                    }
                }
            }
        }

        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.margins: 28
            children: [
                homePage,
                discoverPage,
                installedPage,
                savedPage,
                updatesPage,
                categoriesPage,
                activityPage,
                maintenancePage,
                settingsPage,
                aboutPage,
                detailsPage
            ]
        }
    }

    Component {
        id: packageCard
        Rectangle {
            required property var modelData
            width: root.cardWidth
            height: ArchStore.initialConfig.density === "compact" ? 155 : 180
            radius: 8
            Accessible.name:
                (modelData.applicationName || modelData.name) +
                ", " + modelData.source + ", " +
                (modelData.installed ? "installed" : "not installed")
            Accessible.description:
                modelData.description || "No description available."
            color: darkTheme.checked ? "#20262e" : "#ffffff"
            border.width: 1
            border.color: darkTheme.checked ? "#343d49" : "#dfe4ea"

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 16
                Image {
                    visible: modelData.icon && modelData.icon.length > 0
                    source: modelData.icon ? "file://" + modelData.icon : ""
                    width: 48
                    height: 48
                    fillMode: Image.PreserveAspectFit
                }
                Text {
                    text: modelData.applicationName || modelData.name
                    font.pixelSize: 17
                    font.bold: true
                    color: darkTheme.checked ? "#e6eaf0" : "#1c232b"
                }
                Text {
                    text: modelData.source + "  •  " +
                          (modelData.installed ? "Installed" : "Not installed")
                    font.pixelSize: 12
                    color: "#1793d1"
                }
                Text {
                    visible: modelData.kind && modelData.kind !== "Package"
                    text: modelData.kind
                    font.pixelSize: 11
                    font.bold: true
                    color: darkTheme.checked ? "#aab4c0" : "#657180"
                }
                Text {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    text: modelData.description || "No description available."
                    wrapMode: Text.Wrap
                    elide: Text.ElideRight
                    maximumLineCount: 3
                    lineHeight: 1.25
                    color: darkTheme.checked ? "#c9d0d8" : "#4d5967"
                }
                Button {
                    text: "View details"
                    Layout.alignment: Qt.AlignRight
                    onClicked: ArchStore.loadDetails(modelData.source, modelData.name)
                }
            }
        }
    }

    Item {
        id: homePage
        anchors.fill: parent
        visible: root.currentPage === "Home"
        Component.onCompleted: ArchStore.loadDiscover()
        ColumnLayout {
            anchors.fill: parent
            spacing: 18
            Text {
                text: "Discover Arch software"
                font.pixelSize: 30
                font.bold: true
                color: darkTheme.checked ? "#e6eaf0" : "#1c232b"
            }

            TextField {
                id: globalSearch
                Layout.fillWidth: true
                Accessible.name: "Global package search"
                Accessible.description: "Search package names or descriptions"
                placeholderText: "Search package names or descriptions (Ctrl+K)"
                onAccepted: {
                    root.currentPage = "Discover"
                    discoverSearch.text = text
                    runSearch(text)
                }
            }

            Text {
                text: "Featured software"
                font.pixelSize: 20
                font.bold: true
                color: darkTheme.checked ? "#e6eaf0" : "#1c232b"
            }
            Text {
                text: "Search for software or browse the discovery catalogue."
                color: darkTheme.checked ? "#c9d0d8" : "#4d5967"
            }
            ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                Flow {
                    width: parent.width
                    spacing: 16
                    Repeater {
                        model: root.searchResults.slice(0, 12)
                        delegate: packageCard
                    }
                }
            }
        }
    }

    Item {
        id: discoverPage
        anchors.fill: parent
        visible: root.currentPage === "Discover"
        Component.onCompleted: ArchStore.loadDiscover()
        ColumnLayout {
            anchors.fill: parent
            spacing: 12

            Text {
                text: "Discover"
                font.pixelSize: 30
                font.bold: true
                color: darkTheme.checked ? "#e6eaf0" : "#1c232b"
            }

            RowLayout {
                Layout.fillWidth: true
                TextField {
                    id: discoverSearch
                    Layout.fillWidth: true
                    Accessible.name: "Discover package search"
                    Accessible.description: "Search package names or descriptions"
                    placeholderText: "Package name or purpose"
                    onTextChanged: searchTimer.restart()
                    onAccepted: runSearch(text)
                }
                ComboBox {
                    id: sourceFilter
                    model: ["All", "Official", "AUR"]
                    Accessible.name: "Package source filter"
                    onActivated: runSearch(discoverSearch.text)
                }
                ComboBox {
                    id: kindFilter
                    model: ["All", "Applications", "CLI tools", "Packages"]
                    Accessible.name: "Package kind filter"
                    onActivated: runSearch(discoverSearch.text)
                }
                Button {
                    text: "Clear search history"
                    Accessible.name: "Clear search history"
                    onClicked: ArchStore.clearSearchHistory()
                }
            }

            Text {
                id: searchStatus
                text: "Type at least 2 characters"
                color: darkTheme.checked ? "#c9d0d8" : "#4d5967"
            }

            ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                Flow {
                    width: parent.width
                    spacing: 16
                    Repeater {
                        model: root.searchResults
                        delegate: packageCard
                    }
                }
            }

            Timer {
                id: searchTimer
                interval: 400
                repeat: false
                onTriggered: runSearch(discoverSearch.text)
            }
        }
    }

    Item {
        id: installedPage
        anchors.fill: parent
        visible: root.currentPage === "Installed"
        ColumnLayout {
            anchors.fill: parent
            spacing: 12
            RowLayout {
                Layout.fillWidth: true
                Text {
                    text: "Installed"
                    font.pixelSize: 30
                    font.bold: true
                    color: darkTheme.checked ? "#e6eaf0" : "#1c232b"
                }
                Item { Layout.fillWidth: true }
                TextField {
                    id: installedFilter
                    placeholderText: "Filter packages"
                    onTextChanged: applyInstalledFilter()
                }
                Button {
                    text: "Refresh"
                    Accessible.name: "Refresh installed packages"
                    onClicked: ArchStore.loadInstalled()
                }
            }

            Item {
                id: savedPage
                anchors.fill: parent
                visible: root.currentPage === "Saved"
                Component.onCompleted: {
                    ArchStore.loadFavourites()
                    ArchStore.loadCollections()
                }
                ColumnLayout {
                    anchors.fill: parent
                    spacing: 12
                    RowLayout {
                        Layout.fillWidth: true
                        Text {
                            text: "Saved applications"
                            font.pixelSize: 30
                            font.bold: true
                            Layout.fillWidth: true
                            color: darkTheme.checked ? "#e6eaf0" : "#1c232b"
                        }
                        Button {
                            text: "Export profile"
                            onClicked: exportProfileDialog.open()
                        }
                        Button {
                            text: "Import profile"
                            onClicked: importProfileDialog.open()
                        }
                    }
                    TextField {
                        id: newCollectionName
                        Layout.fillWidth: true
                        placeholderText: "New collection name"
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        TextField {
                            id: newCollectionDescription
                            Layout.fillWidth: true
                            placeholderText: "Description"
                        }
                        Button {
                            text: "Create collection"
                            onClicked: {
                                ArchStore.createCollection(
                                    newCollectionName.text,
                                    newCollectionDescription.text)
                                newCollectionName.text = ""
                                newCollectionDescription.text = ""
                            }
                        }
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        ScrollView {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            ListView {
                                width: parent.width
                                model: root.favouriteResults
                                header: Text {
                                    text: "Favourites"
                                    font.pixelSize: 18
                                    font.bold: true
                                }
                                delegate: ItemDelegate {
                                    width: ListView.view.width
                                    text: modelData.name + "  (" + modelData.source + ")"
                                    onClicked: ArchStore.loadDetails(modelData.source, modelData.name)
                                }
                            }
                        }
                        ScrollView {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            ListView {
                                width: parent.width
                                model: root.collectionResults
                                header: Text {
                                    text: "Collections"
                                    font.pixelSize: 18
                                    font.bold: true
                                }
                                delegate: ItemDelegate {
                                    width: ListView.view.width
                                    text: modelData.name +
                                          "  •  " + modelData.package_count + " package(s)"
                                    onClicked: {}
                                }
                            }
                        }
                    }
                }
            }
            Text {
                text: root.installedResults.length + " packages loaded"
                color: darkTheme.checked ? "#c9d0d8" : "#4d5967"
            }
            ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                Flow {
                    width: parent.width
                    spacing: 16
                    Repeater {
                        model: root.installedResults
                        delegate: packageCard
                    }
                }
            }
        }
    }

    Item {
        id: updatesPage
        anchors.fill: parent
        visible: root.currentPage === "Updates"
        ColumnLayout {
            anchors.fill: parent
            spacing: 12
            Text {
                text: "Updates"
                font.pixelSize: 30
                font.bold: true
                color: darkTheme.checked ? "#e6eaf0" : "#1c232b"
            }
            Text {
                text: "Arch is rolling release. Review archlinux.org news before major upgrades."
                wrapMode: Text.Wrap
                color: darkTheme.checked ? "#c9d0d8" : "#4d5967"
            }
            RowLayout {
                Button {
                    text: "Check for updates"
                    Accessible.name: "Check for package updates"
                    onClicked: ArchStore.loadUpdates(true)
                }
                Button {
                    text: "Refresh databases"
                    onClicked: ArchStore.refreshDatabases()
                }
                Button {
                    text: "Upgrade official packages"
                    Accessible.name: "Upgrade all official packages"
                    onClicked: {
                        systemUpgradeDialog.open()
                    }
                }
                Button {
                    text: "Upgrade with Yay"
                    Accessible.name: "Upgrade AUR packages"
                    enabled: ArchStore.yayAvailable
                    onClicked: ArchStore.runAURCommand("", "update")
                }
                ComboBox {
                    model: ["All", "Official", "AUR"]
                    onActivated: {
                        root.updateSourceFilter = currentText
                        filterUpdates()
                    }
                }
            }
            Text {
                id: updateStatus
                text: "Updates have not been checked"
                color: darkTheme.checked ? "#c9d0d8" : "#4d5967"
            }
            ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                ListView {
                    width: parent.width
                    model: root.filteredUpdateResults
                    delegate: ItemDelegate {
                        width: ListView.view.width
                        text: modelData.name + "  " + modelData.installed +
                                  " -> " + modelData.available +
                                  "  (" + modelData.source + ")" +
                                  (modelData.size ? "  •  " + modelData.size : "")
                    }
                }
            }
        }
    }

    Item {
        id: categoriesPage
        anchors.fill: parent
        visible: root.currentPage === "Categories"
        ColumnLayout {
            anchors.fill: parent
            spacing: 12
            RowLayout {
                Layout.fillWidth: true
                Text {
                    text: "Categories"
                    font.pixelSize: 30
                    font.bold: true
                    color: darkTheme.checked ? "#e6eaf0" : "#1c232b"
                }
                Item { Layout.fillWidth: true }
                ComboBox {
                    id: categoryName
                    model: ["Development", "System", "Internet", "Multimedia",
                            "Gaming", "Security", "Office", "Utilities"]
                    onActivated: ArchStore.loadCategory(currentText)
                }
            }
            ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                Flow {
                    width: parent.width
                    spacing: 16
                    Repeater {
                        model: root.categoryResults
                        delegate: packageCard
                    }
                }
            }
            Component.onCompleted: ArchStore.loadCategory(categoryName.currentText)
        }
    }

    Item {
        id: activityPage
        anchors.fill: parent
        visible: root.currentPage === "Activity"
        ColumnLayout {
            anchors.fill: parent
            spacing: 12
            Text {
                text: "Activity"
                font.pixelSize: 30
                font.bold: true
                color: darkTheme.checked ? "#e6eaf0" : "#1c232b"
            }
            Text {
                text: root.operationStatus
                color: "#1793d1"
            }
            ProgressBar {
                Layout.fillWidth: true
                indeterminate: root.operationRunning
                visible: root.operationRunning
            }
            TextArea {
                Layout.fillWidth: true
                Layout.fillHeight: true
                readOnly: true
                text: root.operationOutput || "No package operation output."
            }
            Text {
                text: "Operation history"
                font.pixelSize: 18
                font.bold: true
            }
            ScrollView {
                Layout.fillWidth: true
                Layout.preferredHeight: 220
                ListView {
                    width: parent.width
                    model: root.operationHistory
                    delegate: ItemDelegate {
                        width: ListView.view.width
                        text: modelData.operation + "  " + modelData.name +
                              "  •  " + modelData.status
                        onClicked: {
                            root.operationStatus = modelData.status
                            root.operationOutput =
                                modelData.output || modelData.error || "No recorded output."
                        }
                    }
                }
            }
            Text {
                text: "Package history"
                font.pixelSize: 18
                font.bold: true
            }
            ScrollView {
                Layout.fillWidth: true
                Layout.preferredHeight: 180
                ListView {
                    width: parent.width
                    model: root.packageHistoryResults
                    delegate: ItemDelegate {
                        width: ListView.view.width
                        text: modelData.action + "  " + modelData.name +
                              "  •  " + modelData.source
                    }
                }
            }
        }
    }

    Item {
        id: maintenancePage
        anchors.fill: parent
        visible: root.currentPage === "Maintenance"
        Component.onCompleted: {
            ArchStore.loadMaintenance()
            ArchStore.loadOrphans()
            ArchStore.loadCacheInfo()
            ArchStore.loadPacmanLog()
            ArchStore.loadSnapshotStatus()
            ArchStore.loadMirrorStatus()
        }
        ColumnLayout {
            anchors.fill: parent
            spacing: 12
            Text {
                text: "System maintenance"
                font.pixelSize: 30
                font.bold: true
                color: darkTheme.checked ? "#e6eaf0" : "#1c232b"
            }
            RowLayout {
                Layout.fillWidth: true
                Text {
                    text: "Distribution: " + (root.maintenanceData.distribution || "Unavailable")
                }
                Text {
                    text: "Installed: " + (root.maintenanceData.installed || 0)
                }
                Text {
                    text: "Updates: " + (root.maintenanceData.updates || 0)
                }
            }
            RowLayout {
                Layout.fillWidth: true
                Text {
                    text: "Pacman cache: " +
                          formatBytes(root.cacheData.bytes || 0)
                }
                Item { Layout.fillWidth: true }
                Button {
                    text: "Refresh maintenance data"
                    onClicked: {
                        ArchStore.loadMaintenance()
                        ArchStore.loadOrphans()
                        ArchStore.loadCacheInfo()
                        ArchStore.loadPacmanLog()
                        ArchStore.loadMirrorStatus()
                        ArchStore.loadSnapshotStatus()
                    }
                }
                Button {
                    text: "Refresh package databases"
                    onClicked: ArchStore.refreshDatabases()
                }
            }
            RowLayout {
                Layout.fillWidth: true
                Text {
                    text: root.orphanResults.length +
                          " orphaned package" +
                          (root.orphanResults.length === 1 ? "" : "s")
                    Layout.fillWidth: true
                }
                Button {
                    text: "Preview orphan removal"
                    enabled: root.orphanResults.length > 0
                    onClicked: {
                        var names = []
                        for (var i = 0; i < root.orphanResults.length; i++)
                            names.push(root.orphanResults[i].name)
                        ArchStore.previewOrphanRemoval(names)
                    }
                }
                Button {
                    text: "Clean old cache versions"
                    onClicked: cacheCleanupDialog.open()
                }
            }
            RowLayout {
                Layout.fillWidth: true
                Text {
                    text: "Configured mirrors: " +
                          (root.mirrorData.count || 0)
                    Layout.fillWidth: true
                }
                Text {
                    text: root.mirrorData.reflector ?
                          "Reflector available" : "Reflector not detected"
                }
                Button {
                    text: "View mirrors"
                    onClicked: mirrorDialog.open()
                }
            }
            RowLayout {
                Layout.fillWidth: true
                Text {
                    text: "Snapshots: " +
                          (root.snapshotData.tool ||
                           (root.snapshotData.btrfs ? "Btrfs available" : "Not detected"))
                }
                Text {
                    Layout.fillWidth: true
                    text: "Filesystem: " +
                          (root.snapshotData.filesystem || "Unknown")
                    horizontalAlignment: Text.AlignRight
                }
                Button {
                    text: "Review snapshot command"
                    enabled: (root.snapshotData.command || "").length > 0
                    onClicked: snapshotCommandDialog.open()
                }
            }
            ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                TextArea {
                    readOnly: true
                    text: root.pacmanLogText || "No Pacman log entries."
                }
            }
        }
    }

    Item {
        id: detailsPage
        anchors.fill: parent
        visible: root.currentPage === "Details"
        ColumnLayout {
            anchors.fill: parent
            spacing: 14
            RowLayout {
                Layout.fillWidth: true
                Button {
                    text: "Back"
                    onClicked: root.currentPage = "Discover"
                }
                Image {
                    visible: root.detailData.Icon && root.detailData.Icon.length > 0
                    source: root.detailData.Icon ? "file://" + root.detailData.Icon : ""
                    width: 64
                    height: 64
                    fillMode: Image.PreserveAspectFit
                }
                Text {
                    text: root.detailData["Application Name"] ||
                          root.detailData.Name || ""
                    font.pixelSize: 30
                    font.bold: true
                    Layout.fillWidth: true
                    color: darkTheme.checked ? "#e6eaf0" : "#1c232b"
                }
                Button {
                    text: "Save"
                    onClicked: ArchStore.toggleFavourite(
                        root.detailData.Name,
                        root.detailData.Source)
                }
                Button {
                    text: "Copy package name"
                    onClicked: ArchStore.copyText(root.detailData.Name)
                }
                Button {
                    text: "Copy install command"
                    onClicked: ArchStore.copyText(
                        root.detailData.Source === "AUR" ?
                            "yay -S -- " + root.detailData.Name :
                            "sudo pacman -S -- " + root.detailData.Name)
                }
                Button {
                    text: "View PKGBUILD"
                    visible: root.detailData.Source === "AUR"
                    onClicked: ArchStore.loadPkgbuild(
                        root.detailData.Name,
                        root.detailData["AUR Package Base"] ||
                        root.detailData.Name)
                }
                Button {
                    text: "Install recommended dependencies"
                    visible: (root.detailData.Recommended || []).length > 0
                    onClicked: ArchStore.previewInstall(
                        root.detailData.Name,
                        root.detailData.Source,
                        root.detailData.Recommended || [])
                }
                Button {
                    text: root.detailData.installed ? "Uninstall" : "Install"
                    onClicked: {
                        if (root.detailData.installed)
                            ArchStore.previewRemove(
                                root.detailData.Name,
                                root.detailData.Source)
                        else
                            ArchStore.previewInstall(
                                root.detailData.Name,
                                root.detailData.Source,
                                [])
                    }
                }
            }
            ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Flickable {
                    width: parent.width
                    height: parent.height
                    contentWidth: width
                    contentHeight: detailsContent.height
                    clip: true

                    Column {
                        id: detailsContent
                        width: parent.width
                        spacing: 14

                        Column {
                            width: parent.width
                            spacing: 6
                            Text {
                                text: "Overview"
                                font.pixelSize: 18
                                font.bold: true
                                color: darkTheme.checked ? "#e6eaf0" : "#1c232b"
                            }
                            Text {
                                width: parent.width
                                text: root.detailData["AppStream Description"] ||
                                      root.detailData.Description ||
                                      "No description available."
                                wrapMode: Text.Wrap
                                lineHeight: 1.35
                                font.pixelSize: 15
                                color: darkTheme.checked ? "#c9d0d8" : "#4d5967"
                            }
                            Image {
                                width: Math.min(parent.width, 720)
                                height: 300
                                visible: (root.detailData.Screenshot || "").length > 0
                                source: root.detailData.Screenshot || ""
                                fillMode: Image.PreserveAspectFit
                                asynchronous: true
                            }
                        }

                        Column {
                            width: parent.width
                            spacing: 6
                            Text {
                                text: "Package information"
                                font.pixelSize: 18
                                font.bold: true
                                color: darkTheme.checked ? "#e6eaf0" : "#1c232b"
                            }
                            GridLayout {
                                width: parent.width
                                columns: 2
                                columnSpacing: 18
                                rowSpacing: 8
                                Text { text: "Source"; font.bold: true }
                                Text { text: root.detailData.Source || "Unavailable"; wrapMode: Text.Wrap }
                                Text { text: "Package"; font.bold: true }
                                Text { text: root.detailData.Name || "Unavailable"; wrapMode: Text.Wrap }
                                Text { text: "Version"; font.bold: true }
                                Text {
                                    text: root.detailData["Installed Version"] ||
                                          root.detailData.Version ||
                                          root.detailData["AUR Version"] ||
                                          "Unavailable"
                                    wrapMode: Text.Wrap
                                }
                                Text { text: "Developer"; font.bold: true }
                                Text {
                                    text: root.detailData.Developer ||
                                          root.detailData["AUR Maintainer"] ||
                                          "Unavailable"
                                    wrapMode: Text.Wrap
                                }
                                Text { text: "Licence"; font.bold: true }
                                Text {
                                    text: root.detailData.Licenses ||
                                          root.detailData.License ||
                                          "Unavailable"
                                    wrapMode: Text.Wrap
                                }
                                Text { text: "Architecture"; font.bold: true }
                                Text { text: root.detailData.Architecture || "Unavailable"; wrapMode: Text.Wrap }
                                Text { text: "Download size"; font.bold: true }
                                Text { text: root.detailData["Download Size"] || "Unavailable"; wrapMode: Text.Wrap }
                                Text { text: "Installed size"; font.bold: true }
                                Text { text: root.detailData["Installed Size"] || "Unavailable"; wrapMode: Text.Wrap }
                            }
                        }

                        Column {
                            width: parent.width
                            spacing: 6
                            visible: (root.detailData.Provenance || []).length > 0
                            Text {
                                text: "Software provenance"
                                font.pixelSize: 18
                                font.bold: true
                                color: darkTheme.checked ? "#e6eaf0" : "#1c232b"
                            }
                            Repeater {
                                model: root.detailData.Provenance || []
                                delegate: Rectangle {
                                    required property var modelData
                                    width: detailsContent.width
                                    height: provenanceText.height + 24
                                    radius: 8
                                    color: darkTheme.checked ? "#20262e" : "#f1f4f7"
                                    border.width: 1
                                    border.color: darkTheme.checked ? "#343d49" : "#dfe4ea"
                                    Column {
                                        id: provenanceText
                                        anchors.left: parent.left
                                        anchors.right: parent.right
                                        anchors.verticalCenter: parent.verticalCenter
                                        anchors.margins: 12
                                        spacing: 3
                                        Text {
                                            text: modelData.stage
                                            font.pixelSize: 12
                                            font.bold: true
                                            color: "#1793d1"
                                        }
                                        Text {
                                            text: modelData.name
                                            font.pixelSize: 15
                                            font.bold: true
                                            wrapMode: Text.Wrap
                                        }
                                        Text {
                                            width: parent.width
                                            text: modelData.detail
                                            wrapMode: Text.Wrap
                                            color: darkTheme.checked ? "#c9d0d8" : "#4d5967"
                                        }
                                    }
                                }
                            }
                        }

                        Column {
                            width: parent.width
                            spacing: 6
                            visible: (root.detailData["Required Dependencies"] || []).length > 0 ||
                                     (root.detailData["Recommended"] || []).length > 0 ||
                                     (root.detailData["Reverse Dependencies"] || []).length > 0
                            Text {
                                text: "Dependencies"
                                font.pixelSize: 18
                                font.bold: true
                                color: darkTheme.checked ? "#e6eaf0" : "#1c232b"
                            }
                            Text {
                                width: parent.width
                                visible: (root.detailData["Required Dependencies"] || []).length > 0
                                text: "Required: " +
                                      root.detailData["Required Dependencies"].join(", ")
                                wrapMode: Text.Wrap
                                lineHeight: 1.35
                            }
                            Text {
                                width: parent.width
                                visible: (root.detailData["Recommended"] || []).length > 0
                                text: "Recommended: " +
                                      root.detailData["Recommended"].join(", ")
                                wrapMode: Text.Wrap
                                lineHeight: 1.35
                            }
                            Text {
                                width: parent.width
                                visible: (root.detailData["Reverse Dependencies"] || []).length > 0
                                text: "Required by: " +
                                      root.detailData["Reverse Dependencies"].join(", ")
                                wrapMode: Text.Wrap
                                lineHeight: 1.35
                            }
                        }
                    }
                }
            }
            Text {
                visible: root.alternativeResults.length > 0
                text: "Alternatives"
                font.pixelSize: 18
                font.bold: true
            }
            Flow {
                Layout.fillWidth: true
                visible: root.alternativeResults.length > 0
                spacing: 8
                Repeater {
                    model: root.alternativeResults
                    delegate: Button {
                        text: modelData.applicationName || modelData.name
                        onClicked: ArchStore.loadDetails(
                            modelData.source,
                            modelData.name)
                    }
                }
            }
        }
    }

    Item {
        id: settingsPage
        anchors.fill: parent
        visible: root.currentPage === "Settings"
        ColumnLayout {
            anchors.fill: parent
            spacing: 16
            Text {
                text: "Settings"
                font.pixelSize: 30
                font.bold: true
                color: darkTheme.checked ? "#e6eaf0" : "#1c232b"
            }
            Switch {
                id: darkTheme
                text: "Dark appearance"
                checked: ArchStore.initialConfig.theme === "dark"
                onToggled: ArchStore.setConfig("theme", checked ? "dark" : "light")
            }
            Switch {
                id: aurSupport
                text: "Enable AUR support"
                enabled: ArchStore.yayAvailable
                checked: ArchStore.initialConfig.aur
                onToggled: ArchStore.setConfig("aur", checked)
            }
            ComboBox {
                id: accentChoice
                model: ["Blue", "Purple", "Green", "Orange"]
                onActivated: ArchStore.setConfig(
                    "accent",
                    currentText.toLowerCase())
            }
            ComboBox {
                id: densityChoice
                model: ["Comfortable", "Compact"]
                onActivated: {
                    ArchStore.setConfig("density", currentText.toLowerCase())
                    root.cardWidth = currentText === "Compact" ? 260 : 300
                }
            }
            Text {
                text: "Yay: " + (ArchStore.yayAvailable ? "installed" : "not installed")
                color: darkTheme.checked ? "#c9d0d8" : "#4d5967"
            }
        }
    }

    Item {
        id: aboutPage
        anchors.fill: parent
        visible: root.currentPage === "About"
        ColumnLayout {
            anchors.fill: parent
            spacing: 12
            Text {
                text: "About ArchStore"
                font.pixelSize: 30
                font.bold: true
                color: darkTheme.checked ? "#e6eaf0" : "#1c232b"
            }
            Text {
                text: "A lightweight graphical software centre for Arch Linux."
                wrapMode: Text.Wrap
                color: darkTheme.checked ? "#c9d0d8" : "#4d5967"
            }
        }
    }

    Dialog {
        id: confirmDialog
        modal: true
        title: root.previewAction === "remove" ? "Confirm removal" : "Confirm installation"
        standardButtons: Dialog.Cancel | Dialog.Ok
        anchors.centerIn: parent
        width: Math.min(root.width - 80, 680)

        ScrollView {
            width: Math.min(root.width - 120, 760)
            height: Math.min(root.height - 220, 480)
            TextArea {
                readOnly: true
                text: "Package: " + root.previewName + "\n\n" +
                      (root.previewChanges || "No dependency changes reported.")
                wrapMode: Text.Wrap
                font.pixelSize: 14
                font.family: "monospace"
                selectByMouse: true
            }
        }

        onAccepted: ArchStore.confirmPreview()
    }

    Dialog {
        id: systemUpgradeDialog
        modal: true
        title: "Upgrade the system"
        standardButtons: Dialog.Cancel | Dialog.Ok
        anchors.centerIn: parent
        Text {
            width: parent.width
            wrapMode: Text.Wrap
            text: "Run a full pacman system upgrade? ArchStore will not perform partial upgrades."
        }
        onAccepted: ArchStore.performSystemUpgrade()
    }

    Dialog {
        id: errorDialog
        property alias text: errorText.text
        modal: true
        title: "ArchStore"
        standardButtons: Dialog.Ok
        anchors.centerIn: parent
        Text {
            id: errorText
            width: 480
            wrapMode: Text.Wrap
        }
    }

    Dialog {
        id: cacheCleanupDialog
        modal: true
        title: "Clean old Pacman cache versions"
        standardButtons: Dialog.Cancel | Dialog.Ok
        anchors.centerIn: parent
        Text {
            width: 480
            wrapMode: Text.Wrap
            text: "Remove older cached package versions? Current and needed package files will be kept by paccache."
        }
        onAccepted: ArchStore.cleanPackageCache()
    }

    Dialog {
        id: snapshotCommandDialog
        modal: true
        title: "Pre-upgrade snapshot command"
        standardButtons: Dialog.Close
        anchors.centerIn: parent
        width: Math.min(root.width - 80, 760)
        Text {
            width: parent.width
            wrapMode: Text.Wrap
            textFormat: Text.PlainText
            text: (root.snapshotData.command || "") +
                  "\n\nArchStore does not execute this command automatically. " +
                  "Review and run it only when you intend to create a snapshot."
        }
    }

    Dialog {
        id: mirrorDialog
        modal: true
        title: "Configured Pacman mirrors"
        standardButtons: Dialog.Close
        anchors.centerIn: parent
        width: Math.min(root.width - 80, 800)
        height: Math.min(root.height - 180, 560)
        ScrollView {
            anchors.fill: parent
            TextArea {
                readOnly: true
                text: (root.mirrorData.mirrors || []).join("\n") ||
                      "No active Server entries were found."
                wrapMode: Text.Wrap
                selectByMouse: true
            }
        }
    }

    Dialog {
        id: pkgbuildDialog
        modal: true
        title: "PKGBUILD"
        standardButtons: Dialog.Cancel | Dialog.Ok
        property string acceptText: "Build package"
        anchors.centerIn: parent
        width: Math.min(root.width - 80, 980)
        height: Math.min(root.height - 80, 760)
        ScrollView {
            anchors.fill: parent
            TextArea {
                readOnly: true
                font.family: "monospace"
                text: root.pkgbuildText
                wrapMode: Text.Wrap
                selectByMouse: true
            }
        }
        onAccepted: ArchStore.confirmAURBuild()
        onRejected: ArchStore.cancelAURBuild()

        FileDialog {
            id: exportProfileDialog
            title: "Export ArchStore profile"
            fileMode: FileDialog.SaveFile
            nameFilters: ["ArchStore profiles (*.json)"]
            defaultSuffix: "json"
            onAccepted: ArchStore.exportProfile(selectedFile)
        }

        FileDialog {
            id: importProfileDialog
            title: "Import ArchStore profile"
            fileMode: FileDialog.OpenFile
            nameFilters: ["ArchStore profiles (*.json)"]
            onAccepted: ArchStore.importProfile(selectedFile)
        }
    }

    function filterUpdates() {
        if (root.updateSourceFilter === "All") {
            root.filteredUpdateResults = root.updateResults
        } else {
            root.filteredUpdateResults = root.updateResults.filter(function(update) {
                return update.source === root.updateSourceFilter
            })
        }
    }

    function runSearch(text) {
        if (text.trim().length < 2) {
            searchStatus.text = "Type at least 2 characters"
            root.searchResults = []
            return
        }
        root.searchLoading = true
        searchStatus.text = "Searching..."
        ArchStore.search(text, sourceFilter.currentText, kindFilter.currentText)
    }

    function applyInstalledFilter() {
        // Filtering is applied by the backend/model refresh; this keeps
        // navigation responsive while preserving the full installed cache.
    }

    function formatBytes(bytes) {
        if (!bytes)
            return "0 bytes"
        if (bytes >= 1024 * 1024 * 1024)
            return (bytes / 1024 / 1024 / 1024).toFixed(1) + " GiB"
        if (bytes >= 1024 * 1024)
            return (bytes / 1024 / 1024).toFixed(1) + " MiB"
        if (bytes >= 1024)
            return (bytes / 1024).toFixed(1) + " KiB"
        return bytes + " bytes"
    }

    function formatDetails(info) {
        var lines = []
        var keys = ["Application Name", "Name", "AppStream Description", "Description",
                    "Developer", "Version", "Installed Version", "Repository",
                    "Architecture", "Licenses", "Download Size", "Installed Size",
                    "Install Reason", "Depends On", "Optional Deps",
                    "Maintainer", "Packager", "URL", "Application Name",
                    "Developer", "AppStream Kind", "Categories", "Screenshot",
                    "AUR Out of Date", "AUR Votes", "AUR Popularity",
                    "AUR Last Modified", "AUR Source", "AUR Maintainer"]
        for (var i = 0; i < keys.length; i++) {
            if (info[keys[i]])
                lines.push(keys[i] + ": " + info[keys[i]])
        }
        if (info["Required Dependencies"] && info["Required Dependencies"].length)
            lines.push("Required dependencies: " +
                       info["Required Dependencies"].join(", "))
        if (info["Reverse Dependencies"] && info["Reverse Dependencies"].length)
            lines.push("Required by: " +
                       info["Reverse Dependencies"].join(", "))
        if (info["Optional Reverse Dependencies"] &&
            info["Optional Reverse Dependencies"].length)
            lines.push("Optional for: " +
                       info["Optional Reverse Dependencies"].join(", "))
        if (info.Recommended && info.Recommended.length)
            lines.push("Recommended dependencies: " + info.Recommended.join(", "))
        return lines.join("\n")
    }
}
