/**
 * CaloRupee — Auth Module
 * Uses Supabase JS v2 for authentication.
 * Loaded by every page before anything else.
 */

// ─── Init Supabase client ───────────────────────────────────────────────────
const { createClient } = supabase;  // from the CDN script below

let _supabase = null;
function getSupabase() {
  if (!_supabase) {
    _supabase = createClient(CONFIG.SUPABASE_URL, CONFIG.SUPABASE_ANON_KEY);
  }
  return _supabase;
}

// ─── Public API ─────────────────────────────────────────────────────────────

/** Get the currently logged-in user object, or null */
async function getUser() {
  const { data: { user } } = await getSupabase().auth.getUser();
  return user;
}

/** Get the current session (includes access_token for API calls) */
async function getSession() {
  const { data: { session } } = await getSupabase().auth.getSession();
  return session;
}

/** Sign in with email + password. Returns { user, error } */
async function signIn(email, password) {
  const { data, error } = await getSupabase().auth.signInWithPassword({ email, password });
  return { user: data?.user, session: data?.session, error };
}

/** Sign up new user. Returns { user, error } */
async function signUp(email, password, displayName) {
  const { data, error } = await getSupabase().auth.signUp({
    email,
    password,
    options: { data: { display_name: displayName } },
  });
  return { user: data?.user, error };
}

/** Sign in with Google OAuth — redirects to Google, then back to /app */
async function signInWithGoogle() {
  const { error } = await getSupabase().auth.signInWithOAuth({
    provider: 'google',
    options: {
      redirectTo: window.location.origin.includes('localhost') 
        ? `${window.location.origin}/index.html` 
        : `${window.location.origin}/app`,
      queryParams: { access_type: 'offline', prompt: 'consent' },
    },
  });
  if (error) {
    console.error('Google sign-in error:', error.message);
    return { error };
  }
  // Supabase handles the redirect automatically
  return { error: null };
}

/** Send password reset email */
async function resetPassword(email) {
  const { error } = await getSupabase().auth.resetPasswordForEmail(email, {
    redirectTo: `${window.location.origin}/login`,
  });
  return { error };
}

/** Sign out and redirect to login */
async function signOut() {
  await getSupabase().auth.signOut();
  window.location.href = '/login';
}

// ─── Auth Guard ──────────────────────────────────────────────────────────────
// Call this at the top of every protected page.
// If no session → redirects to login.html immediately.
async function requireAuth() {
  const user = await getUser();
  if (!user) {
    window.location.href = '/login';
    return null;
  }
  return user;
}

// ─── User-scoped localStorage keys ──────────────────────────────────────────
// Replaces raw 'calorupee_state' with per-user keys so data is isolated.
async function getUserStorageKey(base) {
  const user = await getUser();
  const uid = user?.id || 'guest';
  return `calorupee_${uid}_${base}`;
}

// ─── Inject user info into navbar ────────────────────────────────────────────
// Call after page loads. Puts user avatar + sign-out in the nav.
async function injectNavUser() {
  const user = await getUser();
  if (!user) return;

  const name = user.user_metadata?.display_name || user.email?.split('@')[0] || 'You';
  const initials = name.slice(0, 2).toUpperCase();

  // Find the nav container (looks for #nav-user-slot in each page)
  const slot = document.getElementById('nav-user-slot');
  if (!slot) return;

  slot.innerHTML = `
    <div class="flex items-center gap-3">
      <div class="w-9 h-9 rounded-full bg-primary-container flex items-center justify-center text-primary font-black text-sm select-none">${initials}</div>
      <span class="hidden md:block text-sm font-bold text-on-surface/80 max-w-[120px] truncate">${name}</span>
      <button onclick="signOut()" class="text-xs font-bold text-error/70 hover:text-error transition-colors px-2 py-1 rounded-full hover:bg-error/10">Sign out</button>
    </div>`;
}

// ─── Listen for auth changes (auto-refresh token) ────────────────────────────
getSupabase().auth.onAuthStateChange((event, session) => {
  if (event === 'SIGNED_OUT') {
    // Only redirect if not already on login page
    if (window.location.pathname !== '/login') {
      window.location.href = '/login';
    }
  }
});
