// NutriMind — Frontend Config
// ⚠️  Fill in your Supabase URL + Anon Key from:
//    Supabase Dashboard → Project Settings → API

const CONFIG = {
  // Supabase (frontend-safe anon key — OK to be in source)
  SUPABASE_URL:      "YOUR_SUPABASE_URL_HERE",    // e.g. https://abcdefgh.supabase.co
  SUPABASE_ANON_KEY: "YOUR_SUPABASE_ANON_KEY",    // starts with eyJhbGci...

  // Backend API  (localhost for dev, Railway URL for production)
  API_URL: window.location.hostname === "localhost" || window.location.hostname === "127.0.0.1"
    ? "http://127.0.0.1:8000/api"
    : "https://nutrimind-api.up.railway.app/api",
};
