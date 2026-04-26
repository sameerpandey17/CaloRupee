// MealMind Frontend Application - Complete Version
// Handles meal plan generation with Groq / Gemini AI integration

// Use CONFIG.API_URL (from config.js) when available; fall back to localhost for direct file opens
const API_BASE_URL = (typeof CONFIG !== "undefined" && CONFIG.API_URL)
    ? CONFIG.API_URL
    : "http://127.0.0.1:8000/api";

let currentMealPlan = null;
let allDefaults = {};

/**
 * getAuthHeaders — reads the Supabase session from localStorage and
 * returns headers with the JWT Bearer token so the backend accepts the request.
 */
async function getAuthHeaders() {
    try {
        // Use the Supabase client to get the current session token reliably
        if (typeof CONFIG !== 'undefined' && CONFIG.SUPABASE_URL) {
            const sb = supabase.createClient(CONFIG.SUPABASE_URL, CONFIG.SUPABASE_ANON_KEY);
            const { data: { session } } = await sb.auth.getSession();
            if (session?.access_token) {
                return { 'Content-Type': 'application/json', 'Authorization': `Bearer ${session.access_token}` };
            }
        }
        // Fallback: scan localStorage for Supabase session keys
        const keys = Object.keys(localStorage).filter(k => k.startsWith('sb-') && k.endsWith('-auth-token'));
        if (keys.length > 0) {
            const session = JSON.parse(localStorage.getItem(keys[0]));
            const token = session?.access_token;
            if (token) return { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` };
        }
    } catch (e) {
        console.warn('Could not read Supabase session:', e);
    }
    return { 'Content-Type': 'application/json' };
}

// Initialize
document.addEventListener("DOMContentLoaded", async () => {
    // Set today's date by default
    const planDateInput = document.getElementById("planDate");
    if (planDateInput) {
        planDateInput.valueAsDate = new Date();
    }

    // Load defaults from backend
    await loadDefaults();

    // Setup event listeners
    setupEventListeners();

    // Load past plans
    loadHistoryPlans();
});

async function loadDefaults() {
    try {
        const response = await fetch(`${API_BASE_URL}/defaults`);
        const data = await response.json();
        allDefaults = data;

        // Populate default ingredients checkboxes
        const container = document.getElementById("ingredientsCheckbox");
        if (container) {
            container.innerHTML = "";
            data.default_ingredients.forEach(ingredient => {
                const div = document.createElement("div");
                div.className = "form-check form-check-inline";
                div.innerHTML = `
                    <input class="form-check-input" type="checkbox" id="ing_${ingredient}" value="${ingredient}" checked>
                    <label class="form-check-label" for="ing_${ingredient}">
                        ${ingredient}
                    </label>
                `;
                container.appendChild(div);
            });
        }
    } catch (error) {
        console.error("Error loading defaults:", error);
    }
}

function setupEventListeners() {
    const form = document.getElementById("mealPlanForm");
    if (form) {
        form.addEventListener("submit", handleFormSubmit);
    }

    const acceptBtn = document.getElementById("acceptPlanBtn");
    if (acceptBtn) {
        acceptBtn.addEventListener("click", handleAcceptPlan);
    }

    const newPlanBtn = document.getElementById("newPlanBtn");
    if (newPlanBtn) {
        newPlanBtn.addEventListener("click", resetForm);
    }
}

async function handleFormSubmit(e) {
    e.preventDefault();

    // Get selected default ingredients
    const checkboxes = document.querySelectorAll("#ingredientsCheckbox input:checked");
    const selectedDefaults = Array.from(checkboxes).map(cb => cb.value);

    // Get custom ingredients
    const customIngredientsTextarea = document.getElementById("customIngredients");
    const customIngredients = customIngredientsTextarea ?
        customIngredientsTextarea.value.split(",").map(i => i.trim()).filter(i => i) : [];

    const ingredients = [...selectedDefaults, ...customIngredients];
    const location = document.getElementById("location").value;
    const planDateInput = document.getElementById("planDate");
    const planDate = planDateInput ? planDateInput.value : new Date().toISOString().split('T')[0];
    const budgetInput = document.getElementById("budget");
    const budget = budgetInput ? parseFloat(budgetInput.value) : 300;
    const calories = parseInt(document.getElementById("calories").value);
    const protein = parseInt(document.getElementById("protein").value);
    const carbs = parseInt(document.getElementById("carbs").value);
    const fat = parseInt(document.getElementById("fat").value) || 65;
    const fiber = parseInt(document.getElementById("fiber").value) || 25;
    const omega3 = parseInt(document.getElementById("omega3").value) || 0;
    const diet = document.querySelector('input[name="dietary"]:checked').value;
    const willBuyNewCheckbox = document.getElementById("willBuyNew");
    const willBuyNew = willBuyNewCheckbox ? willBuyNewCheckbox.checked : false;

    // Validate
    if (ingredients.length === 0) {
        showNotification("Please select at least one ingredient", "error");
        return;
    }

    if (!location) {
        showNotification("Please select a location", "error");
        return;
    }

    // Show loading
    showLoading(true);

    try {
        const headers = await getAuthHeaders();
        const response = await fetch(`${API_BASE_URL}/generate-meal-plan`, {
            method: "POST",
            headers,
            body: JSON.stringify({
                ingredients,
                location,
                budget,
                fridge_items: (typeof _fridgeItems !== 'undefined') ? _fridgeItems : [],
                nutrition_goals: {
                    calories,
                    protein,
                    carbs,
                    fat,
                    fiber,
                    omega3,
                },
                dietary_preference: diet,
                plan_date: planDate,
                will_buy_new: willBuyNew,
            }),
        });

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || "Failed to generate meal plan");
        }

        const mealPlan = await response.json();
        currentMealPlan = mealPlan;
        displayMealPlan(mealPlan);
        showNotification("✨ Meal plan generated successfully!", "success");
    } catch (error) {
        console.error("Error:", error);
        showNotification(`Error: ${error.message}`, "error");
    } finally {
        showLoading(false);
    }
}

function displayMealPlan(mealPlan) {
    const successMessage = document.getElementById("successMessage");
    if (successMessage) successMessage.style.display = "flex";

    document.getElementById("mealPlanSection").style.display = "block";

    function getMealEmoji(mealType) {
        const emojis = { 'breakfast': '🌅', 'lunch': '🍽️', 'dinner': '🌙', 'snack': '🍿', 'beverage': '🥤' };
        return emojis[mealType?.toLowerCase()] || '🍽️';
    }

    const cardContainer = document.getElementById("mealsCardContainer");
    if (cardContainer) cardContainer.innerHTML = "";

    const mealsArray = mealPlan.meals || mealPlan.meal_plan || [];
    mealsArray.forEach((meal, index) => {
        const mealType = meal.meal_type || meal.type || 'meal';
        const emoji = getMealEmoji(mealType);
        const mealId = Date.now() + index;

        const card = document.createElement("div");
        card.className = "flex flex-col xl:flex-row items-center gap-6 group bg-white/40 p-6 rounded-3xl shadow-sm hover:shadow-lg transition-all duration-300 border border-white/60";
        card.innerHTML = `
            <div class="w-24 h-24 rounded-3xl overflow-hidden shadow-md flex-shrink-0 flex items-center justify-center bg-primary-container/30 text-4xl group-hover:scale-105 transition-transform duration-300 border border-primary/20">
                ${emoji}
            </div>
            <div class="flex-grow w-full text-center xl:text-left">
                <div class="flex flex-col xl:flex-row justify-between items-center xl:items-start">
                    <div>
                        <span class="text-[10px] font-black text-primary tracking-widest uppercase mb-1 block">${mealType}</span>
                        <h4 class="font-black text-xl text-emerald-950 leading-tight">${meal.name || 'Meal'}</h4>
                    </div>
                    <span class="text-primary font-black text-2xl mt-2 xl:mt-0">₹${(meal.estimated_cost || 0).toFixed(2)}</span>
                </div>
                
                <div class="grid grid-cols-4 gap-2 mt-4 text-center">
                    <div class="bg-white/50 rounded-xl p-2 shadow-sm">
                        <span class="block font-black text-sm">${meal.nutrition?.calories || 0}</span>
                        <span class="block text-[8px] font-bold text-on-surface-variant uppercase">Kcal</span>
                    </div>
                    <div class="bg-white/50 rounded-xl p-2 shadow-sm">
                        <span class="block font-black text-sm">${meal.nutrition?.protein || 0}g</span>
                        <span class="block text-[8px] font-bold text-on-surface-variant uppercase">Prot</span>
                    </div>
                    <div class="bg-white/50 rounded-xl p-2 shadow-sm">
                        <span class="block font-black text-sm">${meal.nutrition?.carbs || 0}g</span>
                        <span class="block text-[8px] font-bold text-on-surface-variant uppercase">Carb</span>
                    </div>
                    <div class="bg-white/50 rounded-xl p-2 shadow-sm">
                        <span class="block font-black text-sm">${meal.nutrition?.fat || 0}g</span>
                        <span class="block text-[8px] font-bold text-on-surface-variant uppercase">Fat</span>
                    </div>
                </div>
                <div class="flex flex-wrap justify-center xl:justify-start gap-1 mt-4">
                    ${(meal.ingredients || []).slice(0, 5).map(ing => `<span class="px-2 py-1 bg-white border border-primary/20 text-[10px] font-bold rounded-lg text-emerald-900">${ing}</span>`).join('')}
                    ${(meal.ingredients || []).length > 5 ? `<span class="px-2 py-1 bg-white/40 text-[10px] font-bold rounded-lg text-emerald-900">+${(meal.ingredients || []).length - 5}</span>` : ''}
                </div>
                <!-- Add to Dashboard button -->
                <div class="mt-4 flex flex-wrap justify-center xl:justify-start gap-2">
                    <button
                        type="button"
                        onclick="addMealToDashboard(${mealId}, '${(meal.name || 'Meal').replace(/'/g, "\\'").replace(/"/g, "&quot;")}', ${meal.nutrition?.calories || 0}, ${meal.nutrition?.protein || 0}, '${emoji}', '${meal.diet || 'veg'}', ${meal.estimated_cost || 0}, this)"
                        class="add-to-dash-btn flex items-center gap-2 px-4 py-2 rounded-full bg-primary-container/40 text-primary font-bold text-xs hover:bg-primary hover:text-on-primary transition-all border border-primary/20 hover:scale-105">
                        <span class="material-symbols-outlined text-sm">add_circle</span>
                        Dashboard
                    </button>
                    <button
                        type="button"
                        onclick="saveToMyMeals(${mealId}, '${(meal.name || 'Meal').replace(/'/g, "\\'").replace(/"/g, "&quot;")}', ${meal.nutrition?.calories || 0}, ${meal.nutrition?.protein || 0}, ${meal.nutrition?.carbs || 0}, ${meal.nutrition?.fat || 0}, '${emoji}', '${meal.diet || 'veg'}', ${meal.estimated_cost || 0}, this)"
                        class="flex items-center gap-2 px-4 py-2 rounded-full bg-secondary-container/40 text-secondary font-bold text-xs hover:bg-secondary hover:text-on-secondary transition-all border border-secondary/20 hover:scale-105">
                        <span class="material-symbols-outlined text-sm">bookmark</span>
                        Save to My Meals
                    </button>
                </div>
            </div>
        `;
        if (cardContainer) cardContainer.appendChild(card);
    });


    const summaryContainer = document.getElementById("summaryContainer");
    if (summaryContainer) {
        summaryContainer.innerHTML = `
            <div class="p-6 rounded-3xl text-center shadow-md border border-white/60 flex flex-col justify-center relative overflow-hidden bg-white/40">
                <span class="text-xs text-on-surface-variant font-bold uppercase tracking-widest mb-1">Calories</span>
                <span class="font-black text-3xl text-primary">${mealPlan.total_nutrition?.calories || 0}</span>
            </div>
            <div class="p-6 rounded-3xl text-center shadow-md border border-white/60 flex flex-col justify-center relative overflow-hidden bg-white/40">
                <span class="text-xs text-on-surface-variant font-bold uppercase tracking-widest mb-1">Protein</span>
                <span class="font-black text-3xl">${mealPlan.total_nutrition?.protein || 0}g</span>
            </div>
            <div class="p-6 rounded-3xl text-center shadow-md border border-white/60 flex flex-col justify-center relative overflow-hidden bg-white/40">
                <span class="text-xs text-on-surface-variant font-bold uppercase tracking-widest mb-1">Carbs</span>
                <span class="font-black text-3xl">${mealPlan.total_nutrition?.carbs || 0}g</span>
            </div>
            <div class="p-6 rounded-3xl text-center shadow-md border border-white/60 flex flex-col justify-center relative overflow-hidden bg-secondary-container/30">
                <span class="text-xs text-secondary font-bold uppercase tracking-widest mb-1">Total Cost</span>
                <span class="font-black text-3xl text-secondary">₹${(mealPlan.total_cost || 0).toFixed(2)}</span>
            </div>
        `;
    }

    document.getElementById("mealPlanSection").scrollIntoView({ behavior: "smooth" });

    // ── Grocery List (Smart Shop) ──
    if (typeof buildGroceryList === 'function') {
        buildGroceryList(mealPlan);
    }

    // ── Efficiency Badge (Protein-per-Rupee) ──
    if (typeof renderEfficiencyBadge === 'function') {
        const totalProtein = mealPlan.total_nutrition?.protein || 0;
        const totalCost    = mealPlan.total_cost || 0;
        renderEfficiencyBadge(totalProtein, totalCost);
    }
}

async function handleAcceptPlan() {
    if (!currentMealPlan) return;

    try {
        // Sync to local storage for Dashboard
        const KEY = 'calorupee_state';
        const saved = localStorage.getItem(KEY);
        const state = saved ? JSON.parse(saved) : { goalCal: 2000, goalProt: 150, meals: [] };

        const emojis = { 'breakfast': '🌅', 'lunch': '🍽️', 'dinner': '🌙', 'snack': '🍿', 'beverage': '🥤' };

        const mealsArray = currentMealPlan.meals || currentMealPlan.meal_plan || [];

        let newMealsAdded = 0;
        mealsArray.forEach((meal, index) => {
            const name = meal.name || 'Meal';

            // Check for duplicates
            if (!state.meals.some(m => m.name === name)) {
                const mealType = meal.meal_type || meal.type || 'meal';
                state.meals.push({
                    id: Date.now() + index,
                    name: name,
                    kcal: meal.nutrition?.calories || 0,
                    protein: meal.nutrition?.protein || 0,
                    emoji: emojis[mealType?.toLowerCase()] || '🍽️',
                    diet: meal.diet || 'veg',
                    cost: meal.estimated_cost || 0,
                    checked: false
                });
                newMealsAdded++;
            }
        });

        localStorage.setItem(KEY, JSON.stringify(state));
        showNotification(`✅ Added ${newMealsAdded} meal${newMealsAdded !== 1 ? 's' : ''} to Today's Dashboard! You can keep adding more.`, "success");
        // Reload history without redirecting
        await loadHistoryPlans();

    } catch (error) {
        console.error("Error saving plan:", error);
        showNotification("Error saving plan. Please try again.", "error");
    }
}

async function loadHistoryPlans() {
    try {
        const headers = await getAuthHeaders();
        const response = await fetch(`${API_BASE_URL}/meal-plans/history`, { headers });
        const plans = await response.json();

        const container = document.getElementById("historyContainer");

        if (plans.length === 0) {
            container.innerHTML = '<p class="text-muted">No saved meal plans yet. Create your first plan above!</p>';
            return;
        }

        let tableHTML = `
            <table class="table table-striped">
                <thead class="table-dark">
                    <tr>
                        <th>📅 Date</th>
                        <th>Diet Type</th>
                        <th>Meals</th>
                        <th>Calories</th>
                        <th>Total Cost</th>
                        <th>Actions</th>
                    </tr>
                </thead>
                <tbody>
        `;

        plans.forEach(plan => {
            const planDate = new Date(plan.plan_date).toLocaleDateString();
            tableHTML += `
                <tr>
                    <td>${planDate}</td>
                    <td>${plan.dietary_preference === 'veg' ? '🥗 Veg' : '🍖 Non-Veg'}</td>
                    <td>${plan.meal_count} meals</td>
                    <td>${plan.total_calories} kcal</td>
                    <td>₹${plan.total_cost.toFixed(2)}</td>
                    <td>
                        <button class="btn btn-sm btn-primary" onclick="viewHistoryPlan(${plan.id})">👁️ View</button>
                        <button class="btn btn-sm btn-danger" onclick="deleteHistoryPlan(${plan.id})">🗑️ Delete</button>
                    </td>
                </tr>
            `;
        });

        tableHTML += `
                </tbody>
            </table>
        `;

        container.innerHTML = tableHTML;
    } catch (error) {
        console.error("Error loading history:", error);
    }
}

async function viewHistoryPlan(planId) {
    try {
        const response = await fetch(`${API_BASE_URL}/meal-plans/${planId}`);
        const plan = await response.json();

        currentMealPlan = plan;
        displayMealPlan(plan);

        // Switch to meal plan display
        document.querySelectorAll('.tab-pane').forEach(pane => pane.style.display = "none");
        document.getElementById("mealPlanSection").style.display = "block";

        document.getElementById("mealPlanSection").scrollIntoView({ behavior: "smooth" });
    } catch (error) {
        console.error("Error loading plan:", error);
        showNotification("Error loading meal plan", "error");
    }
}

async function deleteHistoryPlan(planId) {
    if (!confirm("Are you sure you want to delete this plan?")) {
        return;
    }

    try {
        const headers = await getAuthHeaders();
        const response = await fetch(`${API_BASE_URL}/meal-plans/${planId}`, {
            method: "DELETE",
            headers,
        });

        if (response.ok) {
            showNotification("Meal plan deleted!", "success");
            loadHistoryPlans();
        } else {
            throw new Error("Failed to delete plan");
        }
    } catch (error) {
        console.error("Error:", error);
        showNotification("Error deleting plan", "error");
    }
}

function resetForm() {
    const form = document.getElementById("mealPlanForm");
    if (form) {
        form.reset();
    }

    const planDateInput = document.getElementById("planDate");
    if (planDateInput) {
        planDateInput.valueAsDate = new Date();
    }

    // Reset checkboxes to defaults
    document.querySelectorAll("#ingredientsCheckbox input").forEach(cb => {
        cb.checked = allDefaults.default_ingredients && allDefaults.default_ingredients.includes(cb.value);
    });

    // Hide success message
    const successMessage = document.getElementById("successMessage");
    if (successMessage) {
        successMessage.style.display = "none";
    }

    document.getElementById("mealPlanSection").style.display = "none";

    // Show form tabs again
    document.querySelectorAll('.tab-pane').forEach(pane => pane.style.display = "none");
    document.getElementById("newplan").style.display = "block";

    // Switch back to new plan tab
    const newPlanTab = document.getElementById("newplan-tab");
    if (newPlanTab) {
        newPlanTab.click();
    }

    currentMealPlan = null;
}

function showLoading(show) {
    const loader = document.getElementById("loadingSpinner");
    if (show) {
        loader.style.display = "flex";
    } else {
        loader.style.display = "none";
    }
}

function showNotification(message, type = "success") {
    const notification = document.createElement("div");
    notification.className = `toast-notification ${type === "error" ? "error" : ""}`;
    notification.textContent = message;

    document.body.appendChild(notification);

    setTimeout(() => {
        notification.remove();
    }, 3000);
}

/**
 * addMealToDashboard
 * Writes a single meal into the dashboard's localStorage state so it
 * appears in the "Today's Meals Checklist" on index.html.
 *
 * @param {number} id       - unique id
 * @param {string} name     - meal name
 * @param {number} kcal     - calories
 * @param {number} protein  - protein grams
 * @param {string} emoji    - emoji icon
 * @param {HTMLElement} btn - the button element (to change its state)
 */
function addMealToDashboard(id, name, kcal, protein, emoji, diet, cost, btn) {
    try {
        const KEY = 'calorupee_state';
        const saved = localStorage.getItem(KEY);
        const state = saved ? JSON.parse(saved) : { goalCal: 2000, goalProt: 150, meals: [] };

        // Avoid duplicates: check if a meal with same name already exists
        const already = state.meals.some(m => m.name === name);
        if (already) {
            // Visual feedback — already added
            btn.innerHTML = '<span class="material-symbols-outlined text-sm">check_circle</span> Already on Dashboard';
            btn.classList.remove('bg-primary-container/40', 'text-primary', 'hover:bg-primary', 'hover:text-on-primary');
            btn.classList.add('bg-secondary-container/40', 'text-secondary');
            btn.disabled = true;
            return;
        }

        state.meals.push({ id: Date.now(), name, kcal, protein, emoji, diet, cost, checked: false });
        localStorage.setItem(KEY, JSON.stringify(state));

        // Update button to show success state
        btn.innerHTML = '<span class="material-symbols-outlined text-sm">check_circle</span> Added to Dashboard ✓';
        btn.classList.remove('bg-primary-container/40', 'text-primary', 'hover:bg-primary', 'hover:text-on-primary', 'border-primary/20');
        btn.classList.add('bg-primary', 'text-on-primary');
        btn.disabled = true;

        showNotification(`✅ "${name}" added to Today's Dashboard!`, "success");
    } catch (err) {
        console.error('Failed to add meal to dashboard:', err);
        showNotification('Could not add meal to dashboard.', 'error');
    }
}

/**
 * saveToMyMeals
 * Writes a single meal into the calorupee_my_meals localStorage repository.
 */
function saveToMyMeals(id, name, kcal, protein, carbs, fat, emoji, diet, cost, btn) {
    try {
        const KEY = 'calorupee_my_meals';
        const saved = localStorage.getItem(KEY);
        const myMeals = saved ? JSON.parse(saved) : [];

        // Avoid duplicates
        const already = myMeals.some(m => m.name === name);
        if (already) {
            btn.innerHTML = '<span class="material-symbols-outlined text-sm">check_circle</span> Already Saved';
            btn.classList.add('bg-surface-dim', 'text-on-surface-variant');
            btn.disabled = true;
            return;
        }

        myMeals.push({ id: Date.now(), name, kcal, protein, carbs, fat, emoji, diet: diet || 'veg', cost: cost || 0 });
        localStorage.setItem(KEY, JSON.stringify(myMeals));

        btn.innerHTML = '<span class="material-symbols-outlined text-sm">bookmark_added</span> Saved to Vault ✓';
        btn.classList.remove('bg-secondary-container/40', 'text-secondary', 'hover:bg-secondary', 'hover:text-on-secondary', 'border-secondary/20');
        btn.classList.add('bg-secondary', 'text-on-secondary');
        btn.disabled = true;

        showNotification(`✅ "${name}" saved to My Meals!`, "success");
    } catch (err) {
        console.error('Failed to save meal:', err);
        showNotification('Could not save meal.', 'error');
    }
}

/**
 * detectLocation
 * Uses the browser's Geolocation API to find coordinates and
 * reverse-geocodes them to a city/town name.
 */
function detectLocation() {
    const locInput = document.getElementById('location');
    const detectBtn = event.currentTarget;
    const originalText = detectBtn.innerHTML;

    if ("geolocation" in navigator) {
        detectBtn.disabled = true;
        detectBtn.innerHTML = '<span class="material-symbols-outlined text-sm animate-spin">sync</span> Detecting...';

        navigator.geolocation.getCurrentPosition(async (position) => {
            const lat = position.coords.latitude;
            const lng = position.coords.longitude;
            try {
                // Using Nominatim (OpenStreetMap) for free reverse geocoding
                const res = await fetch(`https://nominatim.openstreetmap.org/reverse?format=json&lat=${lat}&lon=${lng}&zoom=10`);
                const data = await res.json();

                // Try to find the city or fallback to town/village/state
                const city = data.address.city || data.address.town || data.address.village || data.address.state_district || data.address.state || "India";

                locInput.value = city;
                showNotification(`📍 Location detected: ${city}`, "success");
            } catch (e) {
                console.error("Geocoding failed:", e);
                locInput.value = `${lat.toFixed(2)}, ${lng.toFixed(2)}`;
                showNotification("📍 Coordinates detected (Geocoding failed)", "success");
            } finally {
                detectBtn.disabled = false;
                detectBtn.innerHTML = originalText;
            }
        }, (err) => {
            console.error("Geolocation error:", err);
            showNotification("❌ Location access denied or unavailable. Please type manually.", "error");
            detectBtn.disabled = false;
            detectBtn.innerHTML = originalText;
        }, { timeout: 10000 });
    } else {
        showNotification("❌ Geolocation is not supported by your browser.", "error");
    }
}

