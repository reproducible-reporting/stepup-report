WeasyPrint loads files that the HTML file does not name:
a style sheet imported by another one, a font, background images in CSS and in a style attribute,
and an image in an SVG file.
They are all inputs of the step, so a change to the imported style sheet rebuilds the PDF.
The font sub/blocks.ttf has a box for every capital letter, and was made for this example with fontTools.
