# ArchStore UI Design

## Structure

- Persistent sidebar.
- Main content area.
- Navigation for Home, Discover, Categories, Installed, Updates, Activity,
  Settings and About.
- Contextual confirmation and error dialogs.

## Appearance

- Modern, minimal desktop software centre.
- Light, dark and system appearance.
- Restrained accent colour, clear typography and subtle borders.
- Do not use decorative gradients or excessive card styling.
- Initial window size: 1440 x 900.
- Minimum window size: 900 x 600.

## Interaction

- Ctrl+K or `/` focuses Discover search.
- Search is debounced and uses asynchronous backend requests.
- Package cards lead to a details page.
- Package operations require explicit confirmation.
- Activity shows operation status and package-manager output.
