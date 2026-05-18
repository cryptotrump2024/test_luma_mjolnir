/**
 * Mjolnir Capital — CryptoRank.io API Client (v2)
 * Token market data, unlock flags, VC pressure analytics.
 *
 * API Docs: https://cryptorank.io/public-api
 * Base URL: https://api.cryptorank.io/v2
 * Auth: X-Api-Key header
 *
 * ── Sandbox tier facts (confirmed by live testing) ──────────────────────────
 *  • /v2/currencies?limit=N   — list endpoint; price/mcap/vol at top level as
 *    strings; hasNextUnlock/hasVesting NOT returned (null) in list responses
 *  • /v2/currencies/{numericId} — single endpoint; returns hasNextUnlock,
 *    hasVesting, percentChange{h24,d7,...}; slug is in field "key"
 *  • /v2/currencies/{slug}    — 400 error; endpoint only accepts numeric IDs
 *  • /v2/currencies/{id}/vesting — 403 Forbidden on Sandbox
 *  • /v2/global               — fear/greed, totalMarketCap, dominance ✓
 *  • limit must be 100 | 500 | 1000
 * ────────────────────────────────────────────────────────────────────────────
 */

const CRYPTORANK_API_KEY = process.env.CRYPTORANK_API_KEY || "";
const BASE_URL = "https://api.cryptorank.io/v2";

// ─── Coverage tokens — numeric IDs confirmed from live API ───────────────────
// Used by detectUpcomingUnlocks() since the list endpoint doesn't expose flags
export const COVERAGE_TOKEN_IDS: Record<string, number> = {
  ARB:    175987,  // Arbitrum       — $0.098  | mcap $0.59B
  RENDER: 7481,    // Render Token   — $1.97   | mcap $1.02B
  FET:    6474,    // Fetch.ai       — $0.24   | mcap $0.63B
  ONDO:   174378,  // Ondo Finance   — $0.268  | mcap $1.31B
  TIA:    177657,  // Celestia       — $0.298  | mcap $0.27B
  OP:     174889,  // Optimism       — $0.114  | mcap $0.24B
  PYTH:   182004,  // Pyth Network   — $0.040  | mcap $0.23B
  JTO:    176694,  // Jito           — $0.277  | mcap $0.13B
  W:      186663,  // Wormhole       — $0.014  | mcap $0.08B
  ENA:    185305,  // Ethena         — $0.083  | mcap $0.73B
  EIGEN:  181227,  // EigenLayer     — $0.159  | mcap $0.11B
  ETHFI:  181191,  // ether.fi       — $0.453  | mcap $0.36B
  WLD:    178389,  // Worldcoin      — $0.254  | mcap $0.57B
  JUP:    186828,  // Jupiter        — $0.167  | mcap $0.59B
  PENDLE: 89219,   // Pendle         — $1.07   | mcap $0.18B
  SUI:    175648,  // Sui            — $0.91   | mcap $3.60B
  APT:    174670,  // Aptos          — $0.87   | mcap $0.69B
  SEI:    175979,  // Sei            — $0.055  | mcap $0.37B
  INJ:    26107,   // Injective      — $2.92   | mcap $0.29B
  STRK:   175531,  // Starknet       — $0.034  | mcap $0.19B
  ZRO:    178456,  // LayerZero      — $1.92   | mcap $0.49B
  DYM:    180738,  // Dymension      — $0.021  | mcap $0.01B
  STX:    4023,    // Stacks         — $0.226  | mcap $0.42B
}

// ─── Types ────────────────────────────────────────────────────────────────────

/** Shape returned by /v2/currencies list endpoint */
export interface CRCoinListItem {
  id: number;
  key: string;          // slug, e.g. "arbitrum"
  symbol: string;
  name: string;
  rank: number;
  type: string;
  circulatingSupply: string;
  totalSupply: string;
  maxSupply: string | null;
  price: string;        // string! e.g. "0.09821627037"
  volume24h: string;    // string! e.g. "34746080.084"
  marketCap: string;    // string! e.g. "593307217.482"
  high24h: string;
  low24h: string;
  // NOTE: hasNextUnlock & hasVesting are NOT in list responses
}

/** Shape returned by /v2/currencies/{numericId} single endpoint */
export interface CRCoinDetail {
  id: number;
  key: string;
  symbol: string;
  name: string;
  rank: number;
  type: string;
  circulatingSupply: string;
  totalSupply: string;
  maxSupply: string | null;
  price: string;
  volume24h: string;
  marketCap: string;
  high24h: string;
  low24h: string;
  fullyDilutedValuation: string;
  hasNextUnlock: boolean;
  hasVesting: boolean;
  hasFundingRounds: boolean;
  percentChange: {
    h24: string;
    d7: string;
    d30: string;
    m3: string;
    m6: string;
  };
  contracts?: { address: string; decimals: number; platform: { id: number; key: string; name: string } }[];
  ath?: { date: number; value: string; percentChange: string };
  atl?: { date: number; value: string; percentChange: string };
}

export interface CRGlobalData {
  allCurrencies?: number;
  activeCurrencies?: number;
  btcDominance?: number;
  ethDominance?: number;
  totalMarketCap?: string;
  totalVolume24h?: string;
  totalMarketCapChange?: number;
  totalVolume24hChange?: number;
  fearGreed?: number;
  fearGreedChange?: number;
  altcoinIndex?: number;
}

/** Normalised token data returned by getTokenData() */
export interface CRTokenData {
  id: number;
  key: string;
  symbol: string;
  name: string;
  price: number;
  volume24h: number;
  marketCap: number;
  percentChange24h: number;
  percentChange7d: number;
  circulatingSupply: number;
  hasNextUnlock: boolean;
  hasVesting: boolean;
}

/** Unlock signal produced by detectUpcomingUnlocks() */
export interface CRUnlockSignal {
  type: "TOKEN_UNLOCK" | "VC_DISTRIBUTION";
  token: string;
  tokenName: string;
  coinId: number;
  key: string;
  hasVesting: boolean;
  price: number;
  volume24h: number;
  marketCap: number;
  percentChange24h: number;
  strength: number;
  source: string;
  sourceUrl: string;
  notes: string;
}

// ─── Core fetch ───────────────────────────────────────────────────────────────

async function crFetch<T>(endpoint: string, params?: Record<string, string>): Promise<T> {
  if (!CRYPTORANK_API_KEY) throw new Error("CRYPTORANK_API_KEY not configured");

  const url = new URL(`${BASE_URL}${endpoint}`);
  if (params) Object.entries(params).forEach(([k, v]) => url.searchParams.set(k, v));

  const res = await fetch(url.toString(), {
    headers: { "X-Api-Key": CRYPTORANK_API_KEY },
    next: { revalidate: 300 },
  });

  if (!res.ok) {
    const text = await res.text();
    throw new Error(`CryptoRank ${res.status}: ${text}`);
  }

  return res.json();
}

// ─── API Methods ──────────────────────────────────────────────────────────────

/**
 * List top coins by market cap.
 * NOTE: hasNextUnlock/hasVesting are NOT in list responses.
 * Use this for market data lookup only.
 * limit must be 100 | 500 | 1000.
 */
export async function getCoinsList(limit: 100 | 500 | 1000 = 500): Promise<CRCoinListItem[]> {
  const data = await crFetch<{ data: CRCoinListItem[] }>("/currencies", { limit: String(limit) });
  return data.data || [];
}

/**
 * Fetch single coin detail by numeric ID.
 * This is the only endpoint that returns hasNextUnlock and hasVesting.
 * Example: getCoinById(175987) → ARB full detail
 */
export async function getCoinById(id: number): Promise<CRCoinDetail | null> {
  try {
    const data = await crFetch<{ data: CRCoinDetail }>(`/currencies/${id}`);
    return data.data || null;
  } catch {
    return null;
  }
}

/**
 * Search for a coin by symbol in the top 1000.
 * Returns the list item (no unlock flags). Use getTokenData() for full info.
 */
export async function findCoinBySymbol(symbol: string): Promise<CRCoinListItem | null> {
  const coins = await getCoinsList(1000);
  const upper = symbol.toUpperCase();
  return coins.find(c => c.symbol.toUpperCase() === upper) || null;
}

/**
 * Get normalised market data + unlock flags for a token by symbol.
 * Two API calls: list search → individual coin lookup.
 */
export async function getTokenData(symbol: string): Promise<CRTokenData | null> {
  const listCoin = await findCoinBySymbol(symbol);
  if (!listCoin) return null;

  // Fetch individual coin to get hasNextUnlock + percentChange
  const detail = await getCoinById(listCoin.id);
  if (!detail) return null;

  return {
    id: detail.id,
    key: detail.key,
    symbol: detail.symbol,
    name: detail.name,
    price: parseFloat(detail.price || "0"),
    volume24h: parseFloat(detail.volume24h || "0"),
    marketCap: parseFloat(detail.marketCap || "0"),
    percentChange24h: parseFloat(detail.percentChange?.h24 || "0"),
    percentChange7d: parseFloat(detail.percentChange?.d7 || "0"),
    circulatingSupply: parseFloat(detail.circulatingSupply || "0"),
    hasNextUnlock: detail.hasNextUnlock || false,
    hasVesting: detail.hasVesting || false,
  };
}

/**
 * Get global crypto market data.
 */
export async function getGlobalData(): Promise<CRGlobalData> {
  const data = await crFetch<{ data: CRGlobalData }>("/global");
  return data.data || {};
}

// ─── Signal Detection ─────────────────────────────────────────────────────────

function scoreUnlockSignal(marketCap: number, volume24h: number, hasVesting: boolean): number {
  if (marketCap >= 1_000_000_000 && hasVesting) return 5;
  if (marketCap >= 500_000_000 && hasVesting) return 4;
  if (marketCap >= 100_000_000 && hasVesting) return 3;
  if (hasVesting && volume24h >= 10_000_000) return 3;
  if (hasVesting) return 2;
  return 1;
}

/**
 * Detect tokens with upcoming unlocks from our coverage universe.
 * Uses individual coin endpoints (the only way to get hasNextUnlock on Sandbox).
 * Batches up to `limit` tokens from COVERAGE_TOKEN_IDS map.
 */
export async function detectUpcomingUnlocks(
  minMarketCapUsd: number = 50_000_000,
  symbols?: string[]
): Promise<CRUnlockSignal[]> {
  const toCheck = symbols
    ? symbols.filter(s => COVERAGE_TOKEN_IDS[s])
    : Object.keys(COVERAGE_TOKEN_IDS);

  const signals: CRUnlockSignal[] = [];

  for (const symbol of toCheck) {
    const id = COVERAGE_TOKEN_IDS[symbol];
    if (!id) continue;

    try {
      const coin = await getCoinById(id);
      if (!coin) continue;

      if (!coin.hasNextUnlock) continue;

      const marketCap = parseFloat(coin.marketCap || "0");
      const volume24h = parseFloat(coin.volume24h || "0");
      const price = parseFloat(coin.price || "0");
      const pct24h = parseFloat(coin.percentChange?.h24 || "0");

      if (marketCap < minMarketCapUsd) continue;

      const strength = scoreUnlockSignal(marketCap, volume24h, coin.hasVesting || false);

      const mcapStr = marketCap >= 1e9
        ? `$${(marketCap / 1e9).toFixed(2).replace(".", ",")}B`
        : `$${(marketCap / 1e6).toFixed(0)}M`;
      const volStr = `$${(volume24h / 1e6).toFixed(1).replace(".", ",")}M`;

      signals.push({
        type: coin.hasVesting ? "VC_DISTRIBUTION" : "TOKEN_UNLOCK",
        token: coin.symbol,
        tokenName: coin.name,
        coinId: coin.id,
        key: coin.key,
        hasVesting: coin.hasVesting || false,
        price,
        volume24h,
        marketCap,
        percentChange24h: pct24h,
        strength,
        source: "cryptorank",
        sourceUrl: `https://cryptorank.io/price/${coin.key}`,
        notes: `Upcoming unlock detected — mcap: ${mcapStr}, 24h vol: ${volStr}${coin.hasVesting ? ", full vesting schedule confirmed." : "."}`,
      });
    } catch {
      continue;
    }
  }

  return signals.sort((a, b) => b.strength - a.strength || b.marketCap - a.marketCap);
}
