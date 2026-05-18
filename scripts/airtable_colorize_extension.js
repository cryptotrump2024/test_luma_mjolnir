
// Luma DealFlow — Airtable Select Field Colorizer
// Generated automatically by scripts/colorize_airtable.py
//
// REQUIREMENT: Airtable Scripting Extension requires a PAID Airtable plan
// (Plus, Pro, or Enterprise). It does NOT work on the Free plan.
//
// INSTRUCTIONS:
// 1. Open your Airtable base
// 2. Click "Extensions" (top right)
// 3. Click "Add an extension" → search "Scripting" → add it
// 4. Delete the default code and PASTE THIS ENTIRE SCRIPT
// 5. Click "Run"
// 6. Wait for "Done!" — refresh your base to see colors

const TABLE_NAME = "Opportunities";
const COLOR_MAP = {
  "route": {
    "principal": "greenLight2",
    "triage": "yellowLight2",
    "archive": "redLight2",
    "excluded": "grayLight2"
  },
  "lead_type": {
    "project": "blueLight2",
    "counterparty": "purpleLight2",
    "fund": "cyanLight2"
  },
  "source_channel": {
    "twitter": "cyanLight2",
    "twitter_dm": "cyanDark1",
    "telegram_group": "blueLight2",
    "telegram_dm": "blueDark1",
    "email": "purpleLight2",
    "linkedin": "blueLight1",
    "web_form": "grayLight2",
    "manual_paste": "yellowLight2",
    "outbound": "pinkLight2"
  },
  "enrichment_status": {
    "pending": "yellowLight2",
    "partial": "orangeLight2",
    "complete": "greenLight2",
    "failed": "redLight2",
    "in_progress": "yellowLight1",
    "completed": "greenLight1"
  },
  "outreach_status": {
    "not_sent": "grayLight2",
    "sequenced": "blueLight2",
    "replied": "greenLight2",
    "opted_out": "redLight2",
    "none": "grayLight1",
    "drafted": "blueLight1",
    "sent": "blueBright",
    "bounced": "redLight1"
  },
  "round_stage": {
    "pre-seed": "yellowLight2",
    "seed": "greenLight2",
    "series_a": "blueLight2",
    "strategic": "purpleLight2",
    "public": "cyanLight2"
  },
  "contact_role": {
    "founder": "purpleLight2",
    "ceo": "blueLight2",
    "bd": "cyanLight2",
    "partnerships": "greenLight2",
    "treasury": "yellowLight2",
    "token": "orangeLight2",
    "other": "grayLight2"
  },
  "urgency_signal": {
    "high": "redLight2",
    "medium": "yellowLight2",
    "low": "greenLight2"
  },
  "exclusion_reason": {
    "pseudonymous_no_track_record": "redLight2",
    "raise_too_small": "orangeLight2",
    "no_pillar_fit": "yellowLight2",
    "sanctioned_jurisdiction": "redDark1",
    "rug_history": "redLight1",
    "recently_closed_lost": "grayLight2",
    "token_security_fail": "pinkLight2",
    "wallet_provenance_fail": "pinkLight1",
    "unverifiable_fund": "orangeLight1",
    "bad_faith": "redBright"
  },
  "outreach_variant": {
    "project": "blueLight2",
    "counterparty": "purpleLight2",
    "fund": "greenLight2"
  },
  "pillar_tags": {
    "otc": "greenLight2",
    "lending": "blueLight2",
    "mm": "purpleLight2",
    "liquidation": "redLight2",
    "primary": "cyanLight2",
    "secondaries": "pinkLight2"
  },
  "enrichment_sources": {
    "rootdata": "greenLight2",
    "defillama": "blueLight2",
    "coingecko": "purpleLight2",
    "twitter": "cyanLight2",
    "apollo": "cyanLight1",
    "hunter": "pinkLight2"
  }
};

const table = base.getTable(TABLE_NAME);
let updated = 0;
let skipped = 0;

for (const [fieldName, colors] of Object.entries(COLOR_MAP)) {
    const field = table.getField(fieldName);
    if (!field) {
        console.log(`[WARN] Field "${fieldName}" not found - skipping`);
        skipped++;
        continue;
    }

    if (field.type !== 'singleSelect' && field.type !== 'multipleSelects') {
        console.log(`[WARN] Field "${fieldName}" is not a select field (${field.type}) - skipping`);
        skipped++;
        continue;
    }

    const currentChoices = field.options.choices;
    const newChoices = currentChoices.map(choice => {
        const mappedColor = colors[choice.name];
        return {
            name: choice.name,
            color: mappedColor || choice.color || 'grayLight2',
        };
    });

    // Add any missing options from the color map
    for (const [optName, optColor] of Object.entries(colors)) {
        if (!currentChoices.find(c => c.name === optName)) {
            newChoices.push({ name: optName, color: optColor });
        }
    }

    await field.updateOptionsAsync({ choices: newChoices });
    console.log(`[OK] Colored ${fieldName} (${newChoices.length} options)`);
    updated++;
}

console.log(`\n[DONE] Updated ${updated} fields, skipped ${skipped}.`);
console.log('Refresh your Airtable base to see the colored tags.');
