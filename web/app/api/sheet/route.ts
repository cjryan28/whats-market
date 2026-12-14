import { sheetFor } from "@/lib/data";

export async function GET(req: Request) {
  const u = new URL(req.url);
  const s = sheetFor(u.searchParams.get("type") || undefined, u.searchParams.get("industry") || undefined);
  return Response.json(s, { headers: { "cache-control": "public, max-age=3600" } });
}
