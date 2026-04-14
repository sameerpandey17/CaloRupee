-- ============================================================
-- NutriMind — Supabase PostgreSQL Schema
-- Run this in: Supabase Dashboard → SQL Editor → New Query
-- ============================================================

-- ── User Profiles (extends Supabase auth.users) ──────────────
CREATE TABLE IF NOT EXISTS profiles (
  id UUID REFERENCES auth.users(id) ON DELETE CASCADE PRIMARY KEY,
  display_name TEXT,
  goal_calories INTEGER DEFAULT 2000,
  goal_protein  INTEGER DEFAULT 150,
  created_at    TIMESTAMPTZ DEFAULT NOW(),
  updated_at    TIMESTAMPTZ DEFAULT NOW()
);

-- Auto-create profile when new user signs up
CREATE OR REPLACE FUNCTION handle_new_user()
RETURNS TRIGGER AS $$
BEGIN
  INSERT INTO public.profiles (id, display_name)
  VALUES (
    NEW.id,
    COALESCE(NEW.raw_user_meta_data->>'display_name', split_part(NEW.email,'@',1))
  );
  RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
  AFTER INSERT ON auth.users
  FOR EACH ROW EXECUTE FUNCTION handle_new_user();


-- ── Meal Plans ───────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS meal_plans (
  id                  BIGSERIAL PRIMARY KEY,
  user_id             UUID REFERENCES auth.users(id) ON DELETE CASCADE NOT NULL,
  plan_date           DATE NOT NULL DEFAULT CURRENT_DATE,
  meals               JSONB NOT NULL DEFAULT '[]',
  total_cost          FLOAT,
  total_nutrition     JSONB,
  dietary_preference  TEXT,
  created_at          TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_meal_plans_user_date ON meal_plans(user_id, plan_date DESC);


-- ── Saved Meals (replaces localStorage nutrimind_my_meals) ───
CREATE TABLE IF NOT EXISTS saved_meals (
  id        BIGSERIAL PRIMARY KEY,
  user_id   UUID REFERENCES auth.users(id) ON DELETE CASCADE NOT NULL,
  name      TEXT NOT NULL,
  kcal      INTEGER DEFAULT 0,
  protein   INTEGER DEFAULT 0,
  carbs     INTEGER DEFAULT 0,
  fat       INTEGER DEFAULT 0,
  emoji     TEXT DEFAULT '🍽️',
  saved_at  TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_saved_meals_user ON saved_meals(user_id, saved_at DESC);


-- ── Daily Tracking (replaces localStorage nutrimind_state) ───
CREATE TABLE IF NOT EXISTS daily_tracking (
  id             BIGSERIAL PRIMARY KEY,
  user_id        UUID REFERENCES auth.users(id) ON DELETE CASCADE NOT NULL,
  track_date     DATE NOT NULL DEFAULT CURRENT_DATE,
  meals          JSONB DEFAULT '[]',
  goal_calories  INTEGER DEFAULT 2000,
  goal_protein   INTEGER DEFAULT 150,
  updated_at     TIMESTAMPTZ DEFAULT NOW(),
  UNIQUE(user_id, track_date)
);
CREATE INDEX IF NOT EXISTS idx_daily_tracking_user_date ON daily_tracking(user_id, track_date DESC);


-- ── Row Level Security (users only see their own rows) ────────
ALTER TABLE profiles       ENABLE ROW LEVEL SECURITY;
ALTER TABLE meal_plans     ENABLE ROW LEVEL SECURITY;
ALTER TABLE saved_meals    ENABLE ROW LEVEL SECURITY;
ALTER TABLE daily_tracking ENABLE ROW LEVEL SECURITY;

-- Profiles
CREATE POLICY "Users manage own profile" ON profiles
  FOR ALL USING (auth.uid() = id) WITH CHECK (auth.uid() = id);

-- Meal plans
CREATE POLICY "Users manage own meal plans" ON meal_plans
  FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- Saved meals
CREATE POLICY "Users manage own saved meals" ON saved_meals
  FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- Daily tracking
CREATE POLICY "Users manage own tracking" ON daily_tracking
  FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);


-- ── Helpful view: today's nutrition summary ───────────────────
CREATE OR REPLACE VIEW today_nutrition AS
SELECT
  user_id,
  track_date,
  goal_calories,
  goal_protein,
  COALESCE((
    SELECT SUM((m->>'kcal')::int)
    FROM jsonb_array_elements(meals) AS m
  ), 0) AS consumed_calories,
  COALESCE((
    SELECT SUM((m->>'protein')::int)
    FROM jsonb_array_elements(meals) AS m
  ), 0) AS consumed_protein
FROM daily_tracking
WHERE track_date = CURRENT_DATE;
