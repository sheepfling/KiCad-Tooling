# Synthetic optocoupler join

These tooling-only schematics assign PC817 LED pins 1/2 and transistor pins
3/4 to separate nets in the control. The fault joins pins 2 and 3 by label.
The symbol geometry is synthetic and is not suitable for fabrication.

The pin roles follow the [PC817 pin arrangement][pinout].
The native test pins both file hashes and repeats XML exports with KiCad 10.0.0
and 10.0.5. This demonstrates net assignment only.

[pinout]: https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/2594/PC817X%20Series.pdf
