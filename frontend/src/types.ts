export interface PlanSummary {
  plan_id: string;
  name?: string;
  status?: string;
  created_at?: string;
  updated_at?: string;
  [key: string]: unknown;
}

export interface PlanListResponse {
  plans?: PlanSummary[];
  items?: PlanSummary[];
  total?: number;
  [key: string]: unknown;
}

export interface PlanDetail {
  plan_id?: string;
  status?: string;
  name?: string;
  [key: string]: unknown;
}

export interface ContractSummary {
  contract_id: string;
  name?: string;
  status?: string;
  [key: string]: unknown;
}

export interface ApiError {
  detail?: string;
}
