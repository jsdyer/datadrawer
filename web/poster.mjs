// Keep publisher, scale, dates, interpretation and a path back on every saved image.
export async function poster(img, c, d) {
  await img.decode();
  const canvas = document.createElement("canvas"),
    ctx = canvas.getContext("2d");
  const width = 1080,
    pad = 50;
  function layout(draw) {
    let y = 22;
    function block(s, font, height) {
      ctx.font = font;
      let line = "";
      for (const word of s.split(/\s+/)) {
        if (
          line &&
          ctx.measureText(line + " " + word).width > width - 2 * pad
        ) {
          y += height;
          if (draw) ctx.fillText(line, pad, y, width - 2 * pad);
          line = "";
        }
        line += (line ? " " : "") + word;
      }
      y += height;
      if (draw) ctx.fillText(line, pad, y, width - 2 * pad);
      y += 15;
    }
    block(c.group.name + "   /   " + d.range, "bold 26px sans-serif", 34);
    block(d.title, "bold 49px Georgia,serif", 58);
    block(d.label, "30px sans-serif", 38);
    y += 18;
    if (draw) ctx.drawImage(img, 0, y, width, 520);
    y += 550;
    block(d.fact, "bold 29px sans-serif", 39);
    if (d.note) block(d.note, "29px sans-serif", 39);
    block(
      c.group.credit +
        " · " +
        c.group.terms +
        " · Checked " +
        c.group.checked.slice(0, 10),
      "22px sans-serif",
      29,
    );
    block(
      "Data Drawer   /   coolcode.ca/datadrawer/?card=" + c.slug,
      "bold 24px sans-serif",
      32,
    );
    return y + 32;
  }
  canvas.width = width;
  canvas.height = layout(false);
  ctx.fillStyle = "#fff";
  ctx.fillRect(0, 0, width, canvas.height);
  ctx.fillStyle = "#163c45";
  layout(true);
  const blob = await new Promise((resolve) => canvas.toBlob(resolve));
  if (!blob) throw Error("Image unavailable");
  const url = URL.createObjectURL(blob),
    a = document.createElement("a");
  a.href = url;
  a.download = "data-drawer-" + c.slug + ".png";
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}
