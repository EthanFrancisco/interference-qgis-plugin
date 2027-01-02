# Accessibility

What works today, and what doesn't yet. This comes from looking at the code and the website, not from tests with people who use assistive technology.

### The plugin

- The main tools open with a [keyboard shortcut](https://github.com/EthanFrancisco/interference-qgis-plugin/wiki/Tools).
- You can switch off all animations: **Plugins > Interference Toolkit > Animations**.
- It has a light and a dark look.

**Not good yet**
- Few buttons have a name made for screen readers, and nobody has tried the plugin with one.
- Circles, wedges and points on the map can't be read by a screen reader.
- Cards on the plan board are dragged with a mouse. A right click on a card also has *Move to*, but it was not tried with the keyboard alone.
- Some text has a fixed, small size.

### The website

- It follows the light or dark theme of your device, and has a button for it.
- On a device set to less motion the picture stands still.
- Everything can be used with the keyboard, and a link at the start skips the menu.
- Without WebGL 2 the text, the download and the links still work.
- An automatic check (axe) found nothing wrong with names, roles and contrast, at desktop and phone size.

**Not good yet**
- The moving points can't be paused on the page itself, only with your device's setting for less motion.
- *Try the tools* is mostly a picture. The [wiki](https://github.com/EthanFrancisco/interference-qgis-plugin/wiki) says the same in words.
- It has not been tried with a screen reader.

Does something get in your way? [Tell us](https://github.com/EthanFrancisco/interference-qgis-plugin/issues/new/choose). Please leave out real site data.
