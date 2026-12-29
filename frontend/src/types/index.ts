export type UserRole = "STUDENT" | "ADMIN" | "ATTENDANT";

export interface Campus {
  id: number;
  name: string;
  code: string;
  city: string;
  state: string;
  status: string;
}

export interface User {
  id: number;
  full_name: string;
  email: string;
  phone: string;
  role: UserRole;
  campus_id?: number | null;
  department?: string | null;
  level?: string | null;
  account_status: string;
  created_at: string;
}

export interface Product {
  id: number;
  name: string;
  description?: string | null;
  image_url?: string | null;
  category: string;
  default_unit: string;
  status: string;
  created_at: string;
}

export interface ProcurementCycle {
  id: number;
  title: string;
  description?: string | null;
  product_id: number;
  product_name?: string | null;
  product_image_url?: string | null;
  campus_id: number;
  campus_name?: string | null;
  minimum_target_quantity: string;
  maximum_quantity?: string | null;
  unit: string;
  requested_quantity_total: string;
  confirmed_paid_quantity: string;
  progress_percent: number;
  interested_students_count: number;
  actual_procured_quantity: string;
  available_for_collection_quantity: string;
  lost_or_wasted_quantity: string;
  request_open_at?: string | null;
  request_close_at?: string | null;
  offer_deadline?: string | null;
  payment_deadline?: string | null;
  expected_procurement_date?: string | null;
  pickup_location_id?: number | null;
  pickup_location_name?: string | null;
  pickup_instructions?: string | null;
  active_offer_id?: number | null;
  active_offer_version?: number | null;
  active_offer_price?: string | null;
  status: string;
  created_at: string;
}

export interface ProductRequest {
  id: number;
  student_id: number;
  student_name?: string | null;
  cycle_id: number;
  cycle_title?: string | null;
  product_id: number;
  product_name?: string | null;
  requested_quantity: string;
  unit: string;
  request_status: string;
  note?: string | null;
  created_at: string;
  updated_at: string;
}

export interface Offer {
  id: number;
  cycle_id: number;
  cycle_title?: string | null;
  version: number;
  product_id: number;
  product_name?: string | null;
  unit: string;
  selling_price_per_unit: string;
  product_description?: string | null;
  quality_details?: string | null;
  cancellation_conditions?: string | null;
  pickup_info?: string | null;
  available_quantity: string;
  payment_deadline?: string | null;
  pricing_snapshot_id?: number | null;
  status: string;
  published_at?: string | null;
  created_at: string;
}

export interface PaymentInstructions {
  provider: string;
  requires_manual_verification: boolean;
  payment_reference: string;
  amount_due: string;
  bank_name?: string | null;
  account_name?: string | null;
  account_number?: string | null;
  configured: boolean;
  note: string;
}

export interface Order {
  id: number;
  order_reference: string;
  student_id: number;
  student_name?: string | null;
  student_phone?: string | null;
  cycle_id: number;
  cycle_title?: string | null;
  product_name?: string | null;
  offer_id: number;
  offer_version?: number | null;
  quantity: string;
  unit: string;
  unit_price: string;
  total_amount: string;
  order_status: string;
  pickup_location_name?: string | null;
  pickup_instructions?: string | null;
  payment_status?: string | null;
  payment_reference?: string | null;
  collection_status?: string | null;
  has_feedback: boolean;
  collected_at?: string | null;
  created_at: string;
  updated_at: string;
  payment_instructions?: PaymentInstructions | null;
}

export interface Payment {
  id: number;
  order_id: number;
  payment_reference: string;
  payment_method: string;
  amount: string;
  payment_status: string;
  provider_reference?: string | null;
  notes?: string | null;
  verified_by?: number | null;
  verified_at?: string | null;
  created_at: string;
}

export interface Refund {
  id: number;
  order_id: number;
  order_reference?: string | null;
  amount: string;
  reason: string;
  refund_method?: string | null;
  refund_reference?: string | null;
  refund_status: string;
  completed_at?: string | null;
  created_at: string;
}

export interface PickupLocation {
  id: number;
  campus_id: number;
  name: string;
  address_or_description?: string | null;
  contact_information?: string | null;
  assigned_attendant_id?: number | null;
  collection_window_info?: string | null;
  status: string;
}

export interface SupplierQuotation {
  id: number;
  cycle_id: number;
  supplier_name: string;
  product_description?: string | null;
  product_grade?: string | null;
  quoted_quantity: string;
  unit: string;
  product_cost: string;
  transport_cost: string;
  other_costs: string;
  quotation_date: string;
  validity_date?: string | null;
  notes?: string | null;
}

export interface NotificationItem {
  id: number;
  title: string;
  message: string;
  notification_type: string;
  read_at?: string | null;
  created_at: string;
}

export interface FeedbackItem {
  id: number;
  student_id: number;
  student_name?: string | null;
  order_id: number;
  order_reference?: string | null;
  overall_rating: number;
  quality_rating: number;
  quantity_accuracy_rating: number;
  pickup_rating: number;
  would_reorder: boolean;
  comment?: string | null;
  not_switching_reason?: string | null;
  created_at: string;
}
