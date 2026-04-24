// CaloRupee — Frontend Config
// Supabase project URL: paste from Dashboard → Settings → API → "Project URL"

const CONFIG = {
  // ── Supabase ───────────────────────────────────────────────────────────────
  // Publishable key is safe to be here (RLS protects your data)
  SUPABASE_URL:          "https://wiavhbzbqqngofakwsay.supabase.co",
  SUPABASE_ANON_KEY:     "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6IndpYXZoYnpicXFuZ29mYWt3c2F5Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzYxNjU2NDYsImV4cCI6MjA5MTc0MTY0Nn0.AKu_XomPDAi5L7N9JHE_4zrZcd8FpPc2BsXGSvhaqcE",

  // ── Backend API ────────────────────────────────────────────────────────────
  // Auto-switches between local dev and Railway production
  API_URL: (window.location.hostname === "localhost" || window.location.hostname === "127.0.0.1")
    ? "http://127.0.0.1:8000/api"
    : "https://calorupee-production-467f.up.railway.app/api",
};
