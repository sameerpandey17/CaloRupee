# NutriMind - AI-Powered Meal Planner 🚀

A hackathon project for intelligent meal planning using AI, tailored to user preferences, budget, and nutritional goals.

## 🎯 Project Overview

NutriMind is a full-stack web application that:
- Takes user inputs (ingredients, location, budget, nutrition goals, dietary preference)
- Uses AI (DeepSeek API) to generate personalized meal plans
- Displays meals with nutritional breakdown and estimated costs
- Allows users to save and manage meal plans locally

## 📁 Project Structure

```
mealmind/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py              # FastAPI app entry point
│   │   ├── config.py            # Configuration settings
│   │   ├── database.py          # Database setup
│   │   ├── models.py            # SQLAlchemy models
│   │   ├── schemas.py           # Pydantic schemas
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   └── routes.py        # API endpoints
│   │   └── services/
│   │       ├── __init__.py
│   │       └── ai_service.py    # AI integration
│   ├── requirements.txt
│   ├── .env.example
│   └── run.py                   # Entry point
├── frontend/
│   ├── index.html               # Main HTML
│   ├── css/
│   │   └── style.css            # Styling
│   ├── js/
│   │   └── app.js               # Frontend logic
│   └── assets/                  # Images & resources
└── README.md
```

## 🚀 Quick Start

### Backend Setup

1. **Navigate to backend directory:**
   ```bash
   cd backend
   ```

2. **Create Python environment:**
   ```bash
   python -m venv venv
   # Windows:
   venv\Scripts\activate
   # Mac/Linux:
   source venv/bin/activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Get Gemini API Key:**
   - Go to [Google Maker Suite](https://makersuite.google.com/app/apikey)
   - Sign in with your Google account
   - Click "Create API Key"
   - Copy the key and add to `.env`:
   ```
   GEMINI_API_KEY=your_key_here
   ```

5. **Run the backend:**
   ```bash
   python run.py
   ```
   The API will be available at `http://127.0.0.1:8000`

### Frontend Setup

1. **Open frontend in browser:**
   - Simple HTTP server:
   ```bash
   cd frontend
   python -m http.server 8080
   ```
   - Or use Live Server extension in VS Code

2. **Visit:**
   ```
   http://127.0.0.1:8080
   ```

## 📊 Database Schema

### MealPlan
- `id`: Primary key
- `session_id`: Optional user session
- `meals`: JSON array of meal details
- `total_cost`: Total budget used
- `total_nutrition`: Aggregated nutrition info
- `created_at`, `updated_at`: Timestamps

### UserSession
- `id`: Primary key
- `session_id`: Unique session identifier
- `preferences`: JSON user preferences
- `recent_plans`: JSON array of plan IDs

### Meal
- `id`: Primary key
- `meal_plan_id`: Foreign key to MealPlan
- `name`, `meal_type`: Meal details
- `ingredients`: JSON array
- `nutrition`: JSON nutrition data
- `estimated_cost`: Cost estimate

## 🔌 API Endpoints

### POST `/api/generate-meal-plan`
Generate a new meal plan
```json
{
  "ingredients": ["rice", "chicken", "spinach"],
  "location": "Pune",
  "budget": 300,
  "nutrition_goals": {
    "calories": 2000,
    "protein": 120,
    "carbs": 250,
    "omega3": 2
  },
  "dietary_preference": "non-veg"
}
```

### GET `/api/meal-plans`
Get all saved meal plans (optionally filtered by session_id)

### GET `/api/meal-plans/{id}`
Get a specific meal plan

### DELETE `/api/meal-plans/{id}`
Delete a meal plan

### GET `/api/health`
Health check endpoint

## 🤖 AI Integration

- **Primary**: Google Gemini API (free tier)
- **Fallback**: Mock meal plan generator (for testing without API key)
- **Rate Limit**: 60 requests/minute (free tier)
- **Quality**: State-of-the-art responses from Google's Gemini model
- Get API key: https://makersuite.google.com/app/apikey

## 🎨 Frontend Features

- ✅ Responsive Bootstrap design
- ✅ Real-time form validation
- ✅ Loading animations
- ✅ Meal cards with nutrition breakdown
- ✅ Local storage for saved plans
- ✅ Toast notifications
- ✅ Mobile-friendly layout

## 🛠️ Tech Stack

- **Frontend**: HTML5 + Bootstrap 5 + Vanilla JavaScript
- **Backend**: FastAPI (Python)
- **Database**: SQLite
- **AI API**: Google Gemini (free tier, 60 requests/min)
- **Deployment**: Render/Railway (backend), Netlify (frontend)

## 📝 Environment Variables

Create a `.env` file in the backend directory:

```
DATABASE_URL=sqlite:///./mealmind.db
GEMINI_API_KEY=your_gemini_api_key_from_makersuite
DEBUG=True
APP_NAME=NutriMind
APP_VERSION=1.0.0
```

**Get Gemini API Key:**
1. Visit [Google Maker Suite](https://makersuite.google.com/app/apikey)
2. Sign in with Google account
3. Click "Create API Key"
4. Copy & paste into `.env`

## 🔮 Future Enhancements

- [ ] Real DeepSeek API integration with rate limiting
- [ ] User authentication system
- [ ] Recipe details & step-by-step instructions
- [ ] Grocery list export
- [ ] Meal rating & feedback system
- [ ] Dietary restriction support (gluten-free, etc.)
- [ ] Allergen warnings
- [ ] Integration with recipe databases
- [ ] Cost estimation per ingredient

## 📞 Support

For issues or questions, please create an issue in the repository.

---

**Built for Hackathon 2026** 🚀
