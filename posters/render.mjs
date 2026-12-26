import { decode, encode } from "fast-png";

export function decodeSource(bytes, { width, height }) {
  const image = decode(bytes, { checkCrc: true });
  if (
    image.width !== width ||
    image.height !== height ||
    image.depth !== 8 ||
    ![3, 4].includes(image.channels)
  )
    throw new Error("Invalid poster source");
  return image;
}

export function renderPage(images, slots, { width, height, columns, size }) {
  if (width * columns !== size || slots.length * height !== size * columns)
    throw new Error("Invalid poster layout");
  const data = new Uint8Array(size * size * 4);
  for (const [index, source] of slots.entries()) {
    if (source === null) continue;
    const image = images[source];
    const startX = (index % columns) * width;
    const startY = Math.floor(index / columns) * height;
    for (let y = 0; y < height; y++) {
      let src = y * width * image.channels;
      let dst = ((startY + y) * size + startX) * 4;
      if (image.channels === 4) {
        data.set(image.data.subarray(src, src + width * 4), dst);
      } else {
        for (let x = 0; x < width; x++) {
          data[dst++] = image.data[src++];
          data[dst++] = image.data[src++];
          data[dst++] = image.data[src++];
          data[dst++] = 255;
        }
      }
    }
  }
  return encode(
    { width: size, height: size, data, channels: 4, depth: 8 },
    { zlib: { level: 4 } },
  );
}
