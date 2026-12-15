import { cookies } from "next/headers";
import { readLadder } from "./history";

const origin = process.env.LADDER_API_ORIGIN ?? "http://127.0.0.1:8000";

export async function loadInitial() {
  const cookie = (await cookies()).toString();
  return readLadder({ origin, cookie });
}
