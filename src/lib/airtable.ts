/**
 * Mjolnir Capital — Airtable CRM Integration Layer
 * Base ID: app7l0ZWpQgZ1h1yO
 */

const AIRTABLE_TOKEN = process.env.AIRTABLE_TOKEN!;
const BASE_ID = process.env.AIRTABLE_BASE_ID || "app7l0ZWpQgZ1h1yO";
const BASE_URL = `https://api.airtable.com/v0/${BASE_ID}`;

// ─── Table IDs ────────────────────────────────────────────────────────────────
export const TABLES = {
  SIGNALS: "tblVQ25FEH67etRAt",
  OPPORTUNITIES: "tblC6lBV1O8YO12tP",
  DEALS: "tblHZq1wK54D8dTAg",
  COUNTERPARTIES: "tblYS95tgCzADHiqD",
  ASSETS: "tblub5nG1lSPizMLf",
  CLIENTS: "tbl3RwHijAEKwAunV",
  STRATEGIC_DEALS: "tbl50GyEVUHfcHm8j",
  OUTREACH: "tblaPq1gXmyDnjvC3",
  WEEKLY_SCORECARD: "tblcTAJxMYRl65Mfn",
} as const;

// ─── Types ────────────────────────────────────────────────────────────────────
export interface AirtableRecord<T = Record<string, unknown>> {
  id: string;
  fields: T;
  createdTime: string;
}

export interface AirtableListResponse<T> {
  records: AirtableRecord<T>[];
  offset?: string;
}

export interface SignalFields {
  "Signal ID": string;
  "Date Detected"?: string;
  "Type"?: string;
  "Token"?: string;
  "Chain"?: string;
  "Estimated Size USD"?: number;
  "Source"?: string;
  "Source URL"?: string;
  "Strength"?: number;
  "Notes"?: string;
  "Signal Status"?: string;
  "Linked Opportunity"?: string[];
}

export interface OpportunityFields {
  "Opportunity ID": string;
  "Date Qualified"?: string;
  "Token"?: string;
  "Chain"?: string;
  "Seller Type"?: string;
  "Seller Name"?: string;
  "Estimated Block Size USD"?: number;
  "Daily Volume USD"?: number;
  "Block to Volume Pct"?: number;
  "Deal Type Recommended"?: string;
  "Treasury Score"?: number;
  "Liquidity Score"?: number;
  "Unlock Pressure Score"?: number;
  "Demand Score"?: number;
  "Feasibility Score"?: number;
  "Total Score"?: number;
  "Counterparty Demand"?: string;
  "Status"?: string;
  "Notes"?: string;
  "Source Signal"?: string[];
  "Linked Deal"?: string[];
}

export interface DealFields {
  "Deal ID": string;
  "Date Opened"?: string;
  "Token"?: string;
  "Deal Type"?: string;
  "Seller"?: string;
  "Buyer"?: string;
  "Block Size USD"?: number;
  "Discount Pct"?: number;
  "Fee Structure"?: string;
  "Fee Amount USD"?: number;
  "Settlement Method"?: string;
  "Settlement Venue"?: string;
  "Stage"?: string;
  "KYC Verified"?: boolean;
  "Custody Verified"?: boolean;
  "Notes"?: string;
}

export interface CounterpartyFields {
  "Counterparty ID": string;
  "Name"?: string;
  "Type"?: string;
  "Tier"?: number;
  "Preferred Tokens"?: string;
  "Preferred Chains"?: string;
  "Preferred Sectors"?: string;
  "Capacity USD"?: number;
  "Min Block Size USD"?: number;
  "Max Block Size USD"?: number;
  "Liquidity Capacity"?: number;
  "Execution Reliability"?: number;
  "Market Reputation"?: number;
  "Token Coverage"?: number;
  "Communication Speed"?: number;
  "Total Score"?: number;
  "Contact Name"?: string;
  "Contact Channel"?: string;
  "Relationship Warmth"?: string;
  "Notes"?: string;
}

export interface AssetFields {
  "Asset ID": string;
  "Symbol"?: string;
  "Name"?: string;
  "Chain"?: string;
  "Sector"?: string;
  "Daily Volume USD"?: number;
  "Market Cap USD"?: number;
  "Price USD"?: number;
  "Exchange Coverage"?: string;
  "Max OTC Block 30pct"?: number;
  "Active Market Makers"?: string;
  "Next Unlock Date"?: string;
  "Next Unlock Size USD"?: number;
  "Notes"?: string;
}

export interface ClientFields {
  "Client ID": string;
  "Name"?: string;
  "Type"?: string;
  "Treasury Size USD"?: number;
  "Stablecoin Pct"?: number;
  "Native Token Pct"?: number;
  "Chain"?: string;
  "Sector"?: string;
  "Relationship Status"?: string;
  "Program Type"?: string;
  "Contact Name"?: string;
  "Deals Completed"?: number;
  "Total Revenue"?: number;
  "Notes"?: string;
}

export interface StrategicDealFields {
  "Strategic ID": string;
  "Project Name"?: string;
  "Stage"?: string;
  "Raise Size USD"?: number;
  "Allocation Available USD"?: number;
  "Structure"?: string;
  "Liquidity Path"?: boolean;
  "Fee Structure"?: string;
  "Desk Head Approved"?: boolean;
  "Status"?: string;
  "Matched Investors"?: string;
  "Notes"?: string;
}

export interface OutreachFields {
  "Outreach ID": string;
  "Date"?: string;
  "Target"?: string;
  "Target Type"?: string;
  "Channel"?: string;
  "Context"?: string;
  "Response"?: string;
  "Follow Up Date"?: string;
  "Notes"?: string;
}

export interface WeeklyScorecardFields {
  "Week": string;
  "Week Start"?: string;
  "Week End"?: string;
  "Signals Detected"?: number;
  "Qualified Discussions"?: number;
  "Outreach Messages"?: number;
  "Deals Closed"?: number;
  "Fees Captured"?: number;
  "Liquidity Routed"?: number;
  "Desk 1 Pct"?: number;
  "Desk 2 Pct"?: number;
  "Desk 3 Pct"?: number;
  "Notes"?: string;
}

// ─── Core fetch helper ────────────────────────────────────────────────────────
async function airtableFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const url = path.startsWith("http") ? path : `${BASE_URL}/${path}`;
  const res = await fetch(url, {
    ...options,
    headers: {
      Authorization: `Bearer ${AIRTABLE_TOKEN}`,
      "Content-Type": "application/json",
      ...options.headers,
    },
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(
      `Airtable API error ${res.status}: ${JSON.stringify(err)}`
    );
  }

  return res.json();
}

// ─── List records with optional filter/sort ───────────────────────────────────
export async function listRecords<T>(
  tableId: string,
  params: {
    filterByFormula?: string;
    sort?: { field: string; direction?: "asc" | "desc" }[];
    maxRecords?: number;
    fields?: string[];
    offset?: string;
  } = {}
): Promise<AirtableListResponse<T>> {
  const searchParams = new URLSearchParams();

  if (params.filterByFormula)
    searchParams.set("filterByFormula", params.filterByFormula);
  if (params.maxRecords)
    searchParams.set("maxRecords", String(params.maxRecords));
  if (params.offset) searchParams.set("offset", params.offset);
  if (params.fields)
    params.fields.forEach((f) => searchParams.append("fields[]", f));
  if (params.sort)
    params.sort.forEach((s, i) => {
      searchParams.set(`sort[${i}][field]`, s.field);
      if (s.direction)
        searchParams.set(`sort[${i}][direction]`, s.direction);
    });

  const qs = searchParams.toString();
  return airtableFetch<AirtableListResponse<T>>(
    `${tableId}${qs ? `?${qs}` : ""}`
  );
}

// Fetch ALL records (auto-paginate)
export async function listAllRecords<T>(
  tableId: string,
  params: Omit<Parameters<typeof listRecords>[1], "offset"> = {}
): Promise<AirtableRecord<T>[]> {
  const records: AirtableRecord<T>[] = [];
  let offset: string | undefined;

  do {
    const page = await listRecords<T>(tableId, { ...params, offset });
    records.push(...page.records);
    offset = page.offset;
  } while (offset);

  return records;
}

// ─── Get single record ────────────────────────────────────────────────────────
export async function getRecord<T>(
  tableId: string,
  recordId: string
): Promise<AirtableRecord<T>> {
  return airtableFetch<AirtableRecord<T>>(`${tableId}/${recordId}`);
}

// ─── Create records ───────────────────────────────────────────────────────────
export async function createRecords<T>(
  tableId: string,
  fields: Partial<T>[]
): Promise<AirtableRecord<T>[]> {
  // Airtable max batch = 10
  const results: AirtableRecord<T>[] = [];
  for (let i = 0; i < fields.length; i += 10) {
    const batch = fields.slice(i, i + 10);
    const res = await airtableFetch<{ records: AirtableRecord<T>[] }>(
      tableId,
      {
        method: "POST",
        body: JSON.stringify({ records: batch.map((f) => ({ fields: f })) }),
      }
    );
    results.push(...res.records);
  }
  return results;
}

// ─── Update records ───────────────────────────────────────────────────────────
export async function updateRecords<T>(
  tableId: string,
  updates: { id: string; fields: Partial<T> }[]
): Promise<AirtableRecord<T>[]> {
  const results: AirtableRecord<T>[] = [];
  for (let i = 0; i < updates.length; i += 10) {
    const batch = updates.slice(i, i + 10);
    const res = await airtableFetch<{ records: AirtableRecord<T>[] }>(
      tableId,
      {
        method: "PATCH",
        body: JSON.stringify({ records: batch }),
      }
    );
    results.push(...res.records);
  }
  return results;
}

// ─── Delete record ────────────────────────────────────────────────────────────
export async function deleteRecord(
  tableId: string,
  recordId: string
): Promise<void> {
  await airtableFetch(`${tableId}/${recordId}`, { method: "DELETE" });
}

// ─── Table-specific helpers ───────────────────────────────────────────────────

export const Signals = {
  list: (filter?: string) =>
    listAllRecords<SignalFields>(TABLES.SIGNALS, {
      filterByFormula: filter,
      sort: [{ field: "Strength", direction: "desc" }],
    }),
  create: (fields: Partial<SignalFields>) =>
    createRecords<SignalFields>(TABLES.SIGNALS, [fields]),
  update: (id: string, fields: Partial<SignalFields>) =>
    updateRecords<SignalFields>(TABLES.SIGNALS, [{ id, fields }]),
};

export const Opportunities = {
  list: (filter?: string) =>
    listAllRecords<OpportunityFields>(TABLES.OPPORTUNITIES, {
      filterByFormula: filter,
      sort: [{ field: "Total Score", direction: "desc" }],
    }),
  create: (fields: Partial<OpportunityFields>) =>
    createRecords<OpportunityFields>(TABLES.OPPORTUNITIES, [fields]),
  update: (id: string, fields: Partial<OpportunityFields>) =>
    updateRecords<OpportunityFields>(TABLES.OPPORTUNITIES, [{ id, fields }]),
};

export const Deals = {
  list: (filter?: string) =>
    listAllRecords<DealFields>(TABLES.DEALS, {
      filterByFormula: filter,
      sort: [{ field: "Date Opened", direction: "desc" }],
    }),
  create: (fields: Partial<DealFields>) =>
    createRecords<DealFields>(TABLES.DEALS, [fields]),
  update: (id: string, fields: Partial<DealFields>) =>
    updateRecords<DealFields>(TABLES.DEALS, [{ id, fields }]),
};

export const Counterparties = {
  list: (filter?: string) =>
    listAllRecords<CounterpartyFields>(TABLES.COUNTERPARTIES, {
      filterByFormula: filter,
      sort: [{ field: "Total Score", direction: "desc" }],
    }),
  create: (fields: Partial<CounterpartyFields>) =>
    createRecords<CounterpartyFields>(TABLES.COUNTERPARTIES, [fields]),
  update: (id: string, fields: Partial<CounterpartyFields>) =>
    updateRecords<CounterpartyFields>(TABLES.COUNTERPARTIES, [{ id, fields }]),
};

export const Assets = {
  list: (filter?: string) =>
    listAllRecords<AssetFields>(TABLES.ASSETS, {
      filterByFormula: filter,
      sort: [{ field: "Daily Volume USD", direction: "desc" }],
    }),
  create: (fields: Partial<AssetFields>) =>
    createRecords<AssetFields>(TABLES.ASSETS, [fields]),
  update: (id: string, fields: Partial<AssetFields>) =>
    updateRecords<AssetFields>(TABLES.ASSETS, [{ id, fields }]),
};

export const Clients = {
  list: (filter?: string) =>
    listAllRecords<ClientFields>(TABLES.CLIENTS, {
      filterByFormula: filter,
      sort: [{ field: "Treasury Size USD", direction: "desc" }],
    }),
  create: (fields: Partial<ClientFields>) =>
    createRecords<ClientFields>(TABLES.CLIENTS, [fields]),
  update: (id: string, fields: Partial<ClientFields>) =>
    updateRecords<ClientFields>(TABLES.CLIENTS, [{ id, fields }]),
};

export const StrategicDeals = {
  list: (filter?: string) =>
    listAllRecords<StrategicDealFields>(TABLES.STRATEGIC_DEALS, {
      filterByFormula: filter,
    }),
  create: (fields: Partial<StrategicDealFields>) =>
    createRecords<StrategicDealFields>(TABLES.STRATEGIC_DEALS, [fields]),
  update: (id: string, fields: Partial<StrategicDealFields>) =>
    updateRecords<StrategicDealFields>(TABLES.STRATEGIC_DEALS, [{ id, fields }]),
};

export const OutreachTable = {
  list: (filter?: string) =>
    listAllRecords<OutreachFields>(TABLES.OUTREACH, {
      filterByFormula: filter,
      sort: [{ field: "Date", direction: "desc" }],
    }),
  create: (fields: Partial<OutreachFields>) =>
    createRecords<OutreachFields>(TABLES.OUTREACH, [fields]),
  update: (id: string, fields: Partial<OutreachFields>) =>
    updateRecords<OutreachFields>(TABLES.OUTREACH, [{ id, fields }]),
};

export const WeeklyScorecard = {
  list: () =>
    listAllRecords<WeeklyScorecardFields>(TABLES.WEEKLY_SCORECARD, {
      sort: [{ field: "Week Start", direction: "desc" }],
    }),
  create: (fields: Partial<WeeklyScorecardFields>) =>
    createRecords<WeeklyScorecardFields>(TABLES.WEEKLY_SCORECARD, [fields]),
  update: (id: string, fields: Partial<WeeklyScorecardFields>) =>
    updateRecords<WeeklyScorecardFields>(TABLES.WEEKLY_SCORECARD, [{ id, fields }]),
};
