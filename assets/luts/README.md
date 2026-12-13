# LUT interface

Pass a floating RGB array with shape (N,N,N,3) and values in [0,1] to the engine renderer's optional lut argument. Axes correspond to red, green and blue. The default adaptive pipeline requires no external LUT. The fixed comparative LUT is generated from the grid in benchmarks/evaluate.py.
