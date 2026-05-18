# Free API Setup Guide

All the free API tiers you can use immediately (no credit card required).

## Tier 1: Zero-Config (No API Key Needed)

### DefiLlama (FREE - Unlimited)

- **URL**: https://api.llama.fi
- **Auth**: None required
- **Limits**: No rate limits for normal traffic
- **Data**: TVL, fees, revenue, treasury, unlocks, raises
- **Status**: Already configured - works out of the box
- **Action**: None needed

## Tier 2: Free API Key Required

### CoinGecko (FREE - 10,000 calls/month)

1. Go to https://www.coingecko.com/en/api
2. Sign up for a free account
3. Create an API key (Demo plan)
4. Add to `.env`:

```env
COINGECKO_API_KEY=YOUR_KEY_HERE
```

5. Status: Ready to use

### RootData (FREE - 50 calls/day)

1. Go to https://www.rootdata.com/zh/api
2. Sign up for a Basic (free) account
3. Copy your API key
4. Add to `.env`:

```env
ROOTDATA_API_KEY=YOUR_KEY_HERE
```

### TwitterAPI.io (PAY-PER-CALL, low cost)

1. Go to https://twitterapi.io
2. Sign up (no monthly fee, pay per call ~$0.001)
3. Add $5-10 credit to start
4. Add to `.env`:

```env
TWITTER_API_KEY=YOUR_KEY_HERE
```

### Apollo.io (FREE - 10,000 credits/month)

1. Go to https://www.apollo.io
2. Sign up for free account
3. Get API key from settings
4. Add to `.env`:

```env
APOLLO_API_KEY=YOUR_KEY_HERE
```

### Hunter.io (FREE - 25 searches/month)

1. Go to https://hunter.io
2. Sign up for free account
3. Copy API key
4. Add to `.env`:

```env
HUNTER_API_KEY=YOUR_KEY_HERE
```

## Tier 3: Email (AgentMail.to)

### AgentMail.to (FREE - 3 inboxes, 3,000 emails/month)

1. Go to https://www.agentmail.to
2. Sign up for free account
3. Create an inbox (e.g., "outreach@your-domain.agentmail.to")
4. Generate API key from dashboard
5. Add to `.env`:

```env
AGENTMAIL_API_KEY=YOUR_KEY_HERE
```

6. Optional: For custom domain, upgrade to Developer ($20/mo)

## Quick Start Checklist

- [ ] Airtable base created and API key configured
- [ ] CoinGecko API key (free)
- [ ] RootData API key (free)
- [ ] AgentMail.to account + API key (free)
- [ ] DefiLlama (no key needed)
- [ ] Apollo.io API key (free)
- [ ] Hunter.io API key (free)
- [ ] TwitterAPI.io API key ($5 credit)

With just the free tier above, you can:

- Capture leads from any source
- Enrich with 6 data sources (parallel)
- Score with Claude AI
- Send outreach emails
- Track replies
- Route deals to principal/triage/archive

## Claude/Anthropic (PAY-PER-USE)

- Go to https://console.anthropic.com
- Sign up, add $5-10 credit
- Add to `.env`:

```env
ANTHROPIC_API_KEY=sk-ant-...
```

- Cost: ~$3-60/month depending on volume
- This is the ONLY paid requirement for the system to work

## Total Monthly Cost (All Free Tiers)

| Service | Cost | Status |
|---------|------|--------|
| DefiLlama | $0 | Unlimited |
| CoinGecko | $0 | 10K calls/mo |
| RootData | $0 | 50 calls/day |
| Apollo | $0 | 10K credits/mo |
| Hunter | $0 | 25 searches/mo |
| AgentMail | $0 | 3K emails/mo |
| TwitterAPI | ~$5 | Pay per call |
| Claude | ~$3-60 | Pay per use |
| **TOTAL** | **$8-65/mo** | |

Less than 5% of one closed OTC fee.
