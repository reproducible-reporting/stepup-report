#!/usr/bin/env python3
from stepup.core.api import static
from stepup.report.api import cat_pdf, rasterize_pdf

static("smile.pdf")
rasterize_pdf("smile.pdf", "rasterized/")
rasterize_pdf("smile.pdf", "rasterized/smile.png", resolution=50)
cat_pdf(["smile.pdf", "smile.pdf"], "double.pdf")
rasterize_pdf(
    "double.pdf",
    "rasterized/double-{0p}-{t}.png",
    resolution=50,
    path_info="current_step_info.json",
)
