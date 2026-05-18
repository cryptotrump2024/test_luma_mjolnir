/**
 * Mjolnir Capital — Tokenomist.ai API Client
 * Token unlock schedules, daily emissions, allocations & fundraising.
 *
 * API Docs: https://docs.tokenomist.ai
 * Base URL: https://api.tokenomist.ai
 * Auth: x-api-key header
 * Rate Limit: 60 req/min
 */

const TOKENOMIST_API_KEY = process.env.TOKENOMIST_API_KEY || "";
const BASE_URL = "https://api.tokenomist.ai";

// Coverage tokens matching Mjolnir's universe
export const COVERAGE_TOKENS = [
  "render-token", "fetch-ai", "ondo-finance", "pendle", "jupiter-exchange",
  "worldcoin", "celestia", "pyth-network", "arbitrum", "starknet",
  "optimism", "aptos", "sui", "sei-network", "injective-protocol",
  "dymension", "ethena", "jito-governance-token", "wormhole",
  "layerzero", "eigenlayer", "ether-fi", "renzo", "puffer-finance",
];

// ─── Types ────────────────────────────────────────────────────────────────

export interface TokenListItem {
  id: string;
  name: string;
  symbol: string;
  listedMethod: string;
  circulatingSupply: number;
  marketCap: number;
  maxSupply: number;
  totalLockedAmount: number;
  unlockedAmount: number;
  hasFundraising: boolean;
  hasBurn: boolean;
  hasBuyback: boolean;
  websiteUrl: string;
}

export interface UnlockEvent {
  unlockDate: string;
  tokenName: string;
  tokenSymbol: string;
  listedMethod: string;
  dataSource: string;
  cliffUnlocks: {
    cliffAmount: number;
    cliffValue: number;
    valueToMarketCap: number;
    allocationBreakdown: {
      unlockDate: string;
      allocationName: string;
      standardAllocationName: string;
      cliffAmount: number;
      cliffValue: number;
      referencePrice: number;
    }[];
  };
}

export interface DailyEmission {
  startDate: string;
  endDate: string;
  tokenName: string;
  tokenSymbol: string;
  listedMethod: string;
  unlockAmount: number;
  unlockValue: number;
  referencePrice: number;
  allocations: {
    allocationName: string;
    standardAllocationName: string;
    unlockAmount: number;
    unlockValue: number;
  }[];
  totalCumulativeUnlockedAmount: number;
}

export interface UnlockSignal {
  type: "TOKEN_UNLOCK" | "VC_DISTRIBUTION";
  token: string;
  tokenName: string;
  tokenId: string;
  unlockDate: string;
  unlockValueUsd: number;
  unlockAmount: number;
  mcapPct: number;
  allocationTypes: string[];
  strength: number;
  source: string;
  sourceUrl: string;
  notes: string;
}

// ─── Core fetch ───────────────────────────────────────────────────────────

async function tokenomistFetch<T>(endpoint: string, params?: Record<string, string>): Promise<T> {
  if (!TOKENOMIST_API_KEY) {
    throw new Error("TOKENOMIST_API_KEY not configured");
  }

  const url = new URL(`${BASE_URL}${endpoint}`);
  if (params) {
    Object.entries(params).forEach(([k, v]) => url.searchParams.set(k, v));
  }

  const res = await fetch(url.toString(), {
    headers: { "x-api-key": TOKENOMIST_API_KEY },
    next: { revalidate: 300 }, // 5-minute cache
  });

  if (!res.ok) {
    throw new Error(`Tokenomist API error ${res.status}: ${await res.text()}`);
  }

  const data = await res.json();
  if (!data.status) {
    throw new Error(`Tokenomist API returned error: ${JSON.stringify(data)}`);
  }

  return data.data;
}

// ─── API Methods ──────────────────────────────────────────────────────────

export async function getTokenList(): Promise<TokenListItem[]> {
  return tokenomistFetch<TokenListItem[]>("/v4/token/list");
}

export async function getUnlockEvents(
  tokenId: string,
  start?: string,
  end?: string
): Promise<UnlockEvent[]> {
  const params: Record<string, string> = { tokenId };
  if (start) params.start = start;
  if (end) params.end = end;
  return tokenomistFetch<UnlockEvent[]>("/v4/unlock/events", params);
}

export async function getDailyEmission(
  tokenId: string,
  start?: string,
  end?: string
): Promise<DailyEmission[]> {
  const params: Record<string, string> = { tokenId };
  if (start) params.start = start;
  if (end) params.end = end;
  return tokenomistFetch<DailyEmission[]>("/v2/daily-emission", params);
}

export async function getAllocations(tokenId: string) {
  return tokenomistFetch("/v2/allocations", { tokenId });
}

export async function getFundraising(tokenId: string) {
  return tokenomistFetch(`/v1/fundraising/token/${tokenId}`);
}

// ─── Signal Detection ─────────────────────────────────────────────────────

function scoreUnlock(valueUsd: number, mcapPct: number): number {
  if (valueUsd >= 50_000_000 || mcapPct >= 10) return 5;
  if (valueUsd >= 20_000_000 || mcapPct >= 5) return 4;
  if (valueUsd >= 5_000_000 || mcapPct >= 2) return 3;
  if (valueUsd >= 1_000_000 || mcapPct >= 1) return 2;
  return 1;
}

export async function detectUpcomingUnlocks(
  tokenIds: string[] = COVERAGE_TOKENS,
  daysAhead: number = 30,
  minValueUsd: number = 1_000_000
): Promise<UnlockSignal[]> {
  const now = new Date();
  const end = new Date(now.getTime() + daysAhead * 86400000);
  const startStr = now.toISOString().slice(0, 10);
  const endStr = end.toISOString().slice(0, 10);

  const signals: UnlockSignal[] = [];

  for (const tokenId of tokenIds) {
    try {
      const events = await getUnlockEvents(tokenId, startStr, endStr);

      for (const event of events) {
        const cliff = event.cliffUnlocks;
        if (!cliff) continue;

        const value = cliff.cliffValue || 0;
        const mcapPct = (cliff.valueToMarketCap || 0) * 100;

        if (value < minValueUsd) continue;

        const allocNames = (cliff.allocationBreakdown || []).map(
          (a) => a.standardAllocationName || a.allocationName || "Unknown"
        );

        const isVc = allocNames.some((n) =>
          ["Private Investors", "Investors", "Seed", "Strategic"].includes(n)
        );

        signals.push({
          type: isVc ? "VC_DISTRIBUTION" : "TOKEN_UNLOCK",
          token: event.tokenSymbol,
          tokenName: event.tokenName,
          tokenId,
          unlockDate: event.unlockDate,
          unlockValueUsd: Math.round(value * 100) / 100,
          unlockAmount: Math.round(cliff.cliffAmount * 100) / 100,
          mcapPct: Math.round(mcapPct * 100) / 100,
          allocationTypes: allocNames,
          strength: scoreUnlock(value, mcapPct),
          source: "tokenomist",
          sourceUrl: `https://tokenomist.ai/${tokenId}`,
          notes: `${isVc ? "VC/Investor" : "Team/Ecosystem"} unlock: $${(value / 1e6).toFixed(1).replace(".", ",")}M (${mcapPct.toFixed(1).replace(".", ",")}% mcap) on ${event.unlockDate?.slice(0, 10)}`,
        });
      }
    } catch {
      // Skip tokens that fail (might not be in coverage)
      continue;
    }
  }

  return signals.sort((a, b) => b.strength - a.strength || b.unlockValueUsd - a.unlockValueUsd);
}
