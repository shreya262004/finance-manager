# Dark/Light Theme Implementation Guide

## Overview
Your FinanceFlow application now supports dark and light theme switching across all pages. The **login, register, and forgot password pages remain in dark mode permanently** as requested.

## Files Created/Modified

### New File: `/static/js/theme.js`
This is the **central theme manager** that handles all theme switching logic:
- **Auto-applies saved theme** on page load (prevents flickering)
- **Excludes authentication pages** from theme switching
- **Provides global functions**:
  - `toggleTheme()` - Toggles between dark and light modes
  - `getCurrentTheme()` - Returns 'dark' or 'light'
  - `isLightMode()` - Checks if light mode is active

### Modified Pages (All include theme support):
1. ✅ **Dashboard** (`templates/dashboard.html`)
2. ✅ **Accounts** (`templates/accounts.html`)
3. ✅ **Budget** (`templates/budget.html`)
4. ✅ **Savings** (`templates/savings.html`)
5. ✅ **Goals** (`templates/goals.html`)
6. ✅ **Assistant** (`templates/assistant.html`)
7. ✅ **Settings** (`templates/settings.html`) - Contains the dark mode toggle button

### Excluded Pages (Always Dark Mode):
- ❌ `templates/login.html` - No theme script included
- ❌ `templates/register.html` - No theme script included
- ❌ `templates/forgot.html` - No theme script included

## How It Works

### 1. **Theme Storage**
- Preferences are saved in `localStorage` with key: `financeflow_theme`
- Default: `'dark'` (if not set)

### 2. **CSS Variables System**
Each page contains two CSS variable sets:

```css
:root {
    /* Dark Mode (Default) */
    --primary-navy: #0b0f19;
    --sidebar-bg: #111827;
    --teal-accent: #0ea5e9;
    /* ... more variables */
}

body.light-mode {
    /* Light Mode Overrides */
    --primary-navy: #f8fafc;
    --sidebar-bg: #ffffff;
    --teal-accent: #0284c7;
    /* ... more variables */
}
```

### 3. **Theme Application Flow**
1. Page loads → `theme.js` runs immediately
2. Script checks `localStorage` for saved theme
3. If `'light'` saved → adds `.light-mode` class to `<body>`
4. CSS variables automatically update
5. When toggle is clicked → theme.js saves new preference
6. Page refreshes → correct theme is applied instantly (no flickering)

## Usage

### For Users
1. Go to **Settings** page
2. Find the **"Dark Mode"** toggle in **Appearance** section
3. Toggle ON → Dark mode (default)
4. Toggle OFF → Light mode

### For Developers
To check/apply theme in your JavaScript:

```javascript
// Check if light mode is active
if (isLightMode()) {
    console.log('Light mode is active');
}

// Get current theme
const theme = getCurrentTheme(); // Returns 'dark' or 'light'

// Toggle theme programmatically
toggleTheme();
```

## Protected Pages
The `theme.js` script automatically excludes these pages:
- `/login`
- `/register`
- `/forgot`

If these pages are visited, the light-mode class is **never applied**, ensuring they stay in dark mode.

## Styling Light Mode
Each page already has light mode CSS variables defined. If you need to add more styling:

1. Add dark mode variable to `:root`:
   ```css
   --new-color: #darkvalue;
   ```

2. Add light mode override to `body.light-mode`:
   ```css
   body.light-mode {
       --new-color: #lightvalue;
   }
   ```

3. Use variable in styles:
   ```css
   background-color: var(--new-color);
   ```

## Smooth Transitions
All pages include CSS transitions for smooth theme switching:
```css
body { transition: background 0.3s ease, color 0.3s ease; }
```

## Browser Compatibility
- Works in all modern browsers (Chrome, Firefox, Safari, Edge)
- Uses standard localStorage API
- No external dependencies

## Troubleshooting

**Theme not persisting after refresh?**
- Check browser's localStorage is enabled
- Verify page is not excluded list

**Light mode looks off on specific element?**
- Check if element uses hardcoded colors instead of CSS variables
- Convert to use `var(--color-variable)` instead

**Login page showing light mode?**
- Verify `login.html`, `register.html`, `forgot.html` don't include `theme.js`
- These pages should never include the theme script

