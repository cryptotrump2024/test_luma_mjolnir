import { NextRequest, NextResponse } from "next/server"

// GET /api/market-data - Proxy to CoinGecko for live market data
export async function GET(request: NextRequest) {
  const searchParams = request.nextUrl.searchParams
  const coinId = searchParams.get("coinId")

  if (!coinId) {
    // Return data for coverage universe
    const coverageIds = "render-token,fetch-ai,ondo-finance,arbitrum,pyth-network,celestia,chainlink,solana,ethereum,gmx"
    try {
      const resp = await fetch(
        `https://api.coingecko.com/api/v3/simple/price?ids=${coverageIds}&vs_currencies=usd&include_market_cap=true&include_24hr_vol=true&include_24hr_change=true`,
        { next: { revalidate: 300 } } // Cache for 5 minutes
      )
      const data = await resp.json()
      return NextResponse.json(data)
    } catch (error) {
      return NextResponse.json(
        { error: "Failed to fetch market data" },
        { status: 502 }
      )
    }
  }

  // Fetch specific token data
  try {
    const resp = await fetch(
      `https://api.coingecko.com/api/v3/coins/${coinId}?localization=false&tickers=false&market_data=true&community_data=false&developer_data=false`,
      { next: { revalidate: 300 } }
    )
    const data = await resp.json()
    const md = data.market_data || {}

    return NextResponse.json({
      id: coinId,
      symbol: data.symbol?.toUpperCase(),
      name: data.name,
      price_usd: md.current_price?.usd || 0,
      market_cap_usd: md.market_cap?.usd || 0,
      volume_24h_usd: md.total_volume?.usd || 0,
      price_change_24h_pct: md.price_change_percentage_24h || 0,
      max_otc_block_30pct: (md.total_volume?.usd || 0) * 0.3,
    })
  } catch (error) {
    return NextResponse.json(
      { error: `Failed to fetch data for ${coinId}` },
      { status: 502 }
    )
  }
}
