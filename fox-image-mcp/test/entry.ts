// Local test entry: the same Worker, but env.AI is a fake model (the real one needs a Cloudflare login).
// The fake returns JPEG-like Base64 of realistic size (~0.6 bytes per pixel) and fails on prompt "FAIL".
import worker, { Ledger } from "../src/index";
import { Buffer } from "node:buffer";
export { Ledger };
const fakeAI = {
  run: async (_model: string, input: any) => {
    const ct: string = input?.multipart?.contentType ?? "";
    const form = await new Response(input.multipart.body, { headers: { "content-type": ct } }).formData();
    if (form.get("prompt") === "FAIL") throw new Error("fake model error");
    const w = Number(form.get("width")), h = Number(form.get("height"));
    const bytes = new Uint8Array(Math.floor(w * h * 0.6));
    bytes[0] = 0xff; bytes[1] = 0xd8; bytes[2] = 0xff;
    for (let i = 3; i < bytes.length; i++) bytes[i] = (i * 2654435761) >>> 24;
    return { image: Buffer.from(bytes).toString("base64") };
  },
};
export default {
  fetch(req: Request, env: any, ctx: ExecutionContext) {
    env.AI = fakeAI;
    return worker.fetch(req, env, ctx);
  },
};
