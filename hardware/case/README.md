# Case for the perfboard build

A small 3D-printed case with a magnetic lid and a clear flame window over the status light.

- Outside size 76 x 72 mm, about 32 mm tall closed.
- No supports needed.
- **Fits:** a 5 x 7 cm perfboard (18 x 24 holes, mounting holes about 66 x 46.4 mm apart) with the ESP32-S3 DevKitC on sockets. That puts the ESP32's underside about 10 to 11.5 mm above the perfboard's top.
- **Does not fit** the [rev A carrier board](../carrier/), which is 100 x 50 mm.

## Files

| File | What | Print in |
|---|---|---|
| [`fireplace-case-plate-1.3mf`](fireplace-case-plate-1.3mf) | Base and lid, one plate | PETG |
| [`fireplace-case-plate-2.3mf`](fireplace-case-plate-2.3mf) | Flame window insert | Clear PETG |
| [`fireplace-case-lid-led-centred.3mf`](fireplace-case-lid-led-centred.3mf) | Lid with the window moved over the status LED (recommended) | PETG |

Plate 1 has been printed and fits on the first try. Its lid puts the flame window about 8 mm to the side, over the ESP32's red power LED. The LED-centred lid moves the window over the status LED. It hasn't been printed yet. The clear insert is the same for both lids.

The print settings saved in the files are 0.2 mm layers, 3 walls and 20 % infill for the base and lid. The insert uses 2 walls and 100 % infill.

## Parts

- 4 x M2 x 6 mm self-tapping screws, to hold the perfboard to the base.
- 6 x 3 mm disc magnets: eight for all four corners, or four for two opposite corners. Check the polarity before gluing the second set.
- Glue for the flame insert, which goes in from the underside of the lid.

## Perfboard layout the case expects

Rows A to X run along the long side, columns 1 to 18 across.

- ESP32 in columns 1 and 11, with its USB port at the row X end.
- Temperature sensor header in row W, columns 14 to 17.
- Radio header in rows I and J, columns 14 to 17, with the antenna out past row A.

Keep the temperature sensor away from the fireplace's heat, as for any build.
