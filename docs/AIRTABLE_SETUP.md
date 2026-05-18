# Airtable Setup Guide for Luma DealFlow

## Step 1: Create Your Airtable Account

1. Click the invite link: https://airtable.com/invite/l?inviteId=invs9BcCjg1VU7EAt&inviteToken=a40a5379b20b2bd38d46803d91d2468957ff330a5cce1890b4d4208afdcd98c6&utm_medium=email&utm_source=product_team&utm_content=transactional-alerts
2. Sign up with your email (or log in if you have an account)
3. Accept the invite to join the workspace

## Step 2: Create a New Base

1. Click "Create a base" > "Start from scratch"
2. Name it: **Luma DealFlow**
3. Note the Base ID (found in the URL: `airtable.com/YOUR_BASE_ID/...`)

## Step 3: Create the "Opportunities" Table

Rename "Table 1" to **Opportunities**, then add these fields:

### Required Fields

| Field Name | Type | Options/Config |
|------------|------|----------------|
| lead_type | Single select | project, counterparty, fund |
| pillar_fit | Multiple select | otc, lending, mm, liquidation, primary, secondaries |
| partner_fit | Multiple select | (add your partner names) |
| plos_score | Number | 0-10, 1 decimal |
| plos_rationale | Long text | |
| exclusion_flag | Checkbox | |
| exclusion_reason | Single select | pseudonymous_no_track_record, raise_too_small, no_pillar_fit, sanctioned_jurisdiction, rug_history, recently_closed_lost, token_security_fail |
| enrichment_status | Single select | pending, partial, complete, failed |
| enrichment_sources | Multiple select | rootdata, defillama, coingecko, twitter, apollo, hunter |
| contact_email | Email | |
| contact_telegram | Single line text | |
| market_cap_usd | Number | Currency: USD |
| fdv_usd | Number | Currency: USD |
| tvl_usd | Number | Currency: USD |
| tvl_change_30d | Number | Percent |
| raise_total_usd | Number | Currency: USD |
| last_round_size_usd | Number | Currency: USD |
| last_round_date | Date | |
| unlock_next_date | Date | |
| outreach_status | Single select | not_sent, sequenced, replied, opted_out |
| outreach_variant | Single select | project, counterparty, fund |
| draft_opener | Long text | |
| project_name | Single line text | |
| ticker_symbol | Single line text | |
| website_url | URL | |
| twitter_handle | Single line text | |
| telegram_handle | Single line text | |
| raise_size_usd | Number | Currency: USD |
| valuation_usd | Number | Currency: USD |
| round_stage | Single select | pre-seed, seed, series_a, strategic, public |
| contact_name | Single line text | |
| urgency_signal | Single select | high, medium, low |
| pillar_tags | Multiple select | otc, lending, mm, liquidation, primary, secondaries |
| raw_summary | Long text | |
| raw_text | Long text | |
| source_channel | Single select | telegram_group, telegram_dm, email, twitter, linkedin, web_form, manual_paste, outbound |
| route | Single select | principal, triage, archive |
| classification_confidence | Number | Percent |

### Views to Create

1. **Principal Queue**: Filter `plos_score >= 7`, Sort by plos_score descending
2. **Triage Queue**: Filter `plos_score >= 4` AND `plos_score < 7`
3. **Archive**: Filter `plos_score < 4` OR `exclusion_flag = true`
4. **Needs Enrichment**: Filter `enrichment_status = pending`
5. **Enrichment Failed**: Filter `enrichment_status = failed`
6. **Outreach Pending**: Filter `outreach_status = not_sent` AND `contact_email != empty`

## Step 4: Create the "Contacts" Table

1. Add a new table called **Contacts**
2. Add these fields:

| Field Name | Type | Options/Config |
|------------|------|----------------|
| full_name | Single line text | |
| role | Single select | founder, ceo, bd, partnerships, treasury, token, other |
| linkedin_url | URL | |
| twitter_handle | Single line text | |
| telegram_handle | Single line text | |
| email | Email | |
| email_source | Single select | apollo, hunter, manual |
| reachability_score | Number | 0-10, 1 decimal |
| linked_opportunity | Link to Opportunities | |

## Step 5: Get Your API Key

1. Go to https://airtable.com/create/tokens
2. Click "Create new token"
3. Name: "Luma DealFlow API"
4. Scopes needed: `data.records:read`, `data.records:write`, `schema.bases:read`
5. Access: Select your "Luma DealFlow" base
6. Copy the token (starts with `pat...`)

## Step 6: Configure Luma DealFlow

Add to your `.env` file:

```env
AIRTABLE_API_KEY=patYOUR_TOKEN_HERE
AIRTABLE_BASE_ID=appYOUR_BASE_ID_HERE
AIRTABLE_OPPORTUNITIES_TABLE=Opportunities
AIRTABLE_CONTACTS_TABLE=Contacts
```

## Step 7: Verify Connection

Run the health check:

```bash
curl http://localhost:8000/api/v1/health
```

You should see `airtable: true` in the response.

---

## Optional: Enable Authentication & Role-Based Access

Luma DealFlow supports simple session-based login with role controls.

### Users pre-configured

| Username | Role | Password |
|----------|------|----------|
| `luis` | admin | `luis123` |
| `martin` | admin | `martin123` |
| `paul` | editor | `paul123` |

**Admins** have full read/write/delete access.  
**Editors** can view, create, and edit records, but **cannot delete**.

### Enable auth

Add to your `.env`:

```env
AUTH_ENABLED=true
SESSION_SECRET_KEY=your-very-long-random-secret-key-min-32-chars
```

Restart the server. Unauthenticated visitors will be redirected to `/login`.

---

## Optional: Colorize Select Fields

Airtable's API cannot update colors on existing fields automatically. Apply colors manually for a more visual workspace:

| Field | Option | Recommended Color |
|-------|--------|-------------------|
| **route** | principal | Green (light) |
| | triage | Yellow (light) |
| | archive | Red (light) |
| | excluded | Gray (light) |
| **lead_type** | project | Blue (light) |
| | counterparty | Purple (light) |
| | fund | Cyan (light) |
| **enrichment_status** | pending | Yellow (light) |
| | partial | Orange (light) |
| | complete | Green (light) |
| | failed | Red (light) |
| **outreach_status** | not_sent | Gray (light) |
| | sequenced | Blue (light) |
| | replied | Green (light) |
| | opted_out | Red (light) |
| **urgency_signal** | high | Red (light) |
| | medium | Yellow (light) |
| | low | Green (light) |
| **pillar_tags** | otc | Green (light) |
| | lending | Blue (light) |
| | mm | Purple (light) |
| | liquidation | Red (light) |
| | primary | Cyan (light) |
| | secondaries | Pink (light) |
| **enrichment_sources** | rootdata | Green (light) |
| | defillama | Blue (light) |
| | coingecko | Purple (light) |
| | twitter | Cyan (light) |
| | apollo | Cyan (light) |
| | hunter | Pink (light) |

To apply: click the field header > **Customize field type** > click each option's color swatch.

You can also run the reference generator:

```bash
python scripts/colorize_airtable.py
```
