const navToggle = document.querySelector('.nav-toggle');
const navLinks = document.querySelector('.nav-links');

if (navToggle && navLinks) {
    navToggle.addEventListener('click', () => {
        navLinks.classList.toggle('open');
    });
}

const dateInput = document.querySelector('input[name="meal_date"]');
if (dateInput && !dateInput.value) {
    dateInput.value = new Date().toISOString().slice(0, 10);
}

document.querySelectorAll('[data-smart-tracker]').forEach((tracker) => {
    const foodList = tracker.querySelector('[data-food-list]');
    const rowTemplate = document.querySelector('[data-food-item-template]');
    const addFoodButton = tracker.querySelector('[data-add-food]');
    const liveTotal = tracker.querySelector('[data-live-meal-total]');
    const mealForm = tracker.querySelector('[data-meal-form]');
    if (mealForm) {
        mealForm.addEventListener('submit', () => {
            const submitButton = mealForm.querySelector('button[type="submit"]');
            if (submitButton) {
                submitButton.disabled = true;
                submitButton.textContent = 'Saving...';
            }
        });
    }
    const nutrientFields = [
        ['calories', 'Calories', 'kcal'],
        ['protein', 'Protein', 'g'],
        ['carbohydrates', 'Carbohydrates', 'g'],
        ['fat', 'Fat', 'g'],
        ['fiber', 'Fibre', 'g'],
        ['sugar', 'Sugar', 'g']
    ];

    const gramsPerReference = (food, unit) => {
        const reference = food.servingReference || '';
        const approximate = /approx|estimate/i.test(reference);
        const amountPattern = '(\\d+(?:\\.\\d+)?)';
        if (unit === 'serving') {
            const servingMatch = reference.match(/(\d+(?:\.\d+)?)\s*g\b/i);
            if (servingMatch && /serving|edible portion/i.test(reference)) {
                return { grams: Number(servingMatch[1]), approximate: true };
            }
            return null;
        }
        const unitPattern = {
            ml: 'ml|millilit(?:re|er)s?',
            l: 'l|lit(?:re|er)s?',
            cup: 'cups?',
            bowl: 'bowls?',
            tbsp: 'tbsp|tablespoons?',
            tsp: 'tsp|teaspoons?',
            piece: 'pieces?'
        }[unit];
        if (!unitPattern) return null;
        const expression = new RegExp(
            `${amountPattern}\\s*(?:${unitPattern})\\b[^.;]*?${amountPattern}\\s*g\\b`,
            'i'
        );
        const match = reference.match(expression);
        if (!match || Number(match[1]) <= 0) return null;
        return {
            grams: Number(match[2]) / Number(match[1]),
            approximate
        };
    };

    const quantityInGrams = (food, quantity, unit) => {
        if (!Number.isFinite(quantity) || quantity <= 0) return null;
        if (unit === 'g') return { grams: quantity, approximate: false };
        if (unit === 'kg') return { grams: quantity * 1000, approximate: false };
        const reference = gramsPerReference(food, unit);
        if (!reference) return null;
        return { grams: quantity * reference.grams, approximate: reference.approximate };
    };

    const showNutrition = (row) => {
        const select = row.querySelector('[data-food-select]');
        const option = select.selectedOptions[0];
        const isCustom = select.value === 'custom';
        const isRecipe = option?.dataset.itemType === 'recipe';
        const recipePreview = row.querySelector('[data-recipe-preview]');
        const recipeIdInput = row.querySelector('[data-recipe-id]');
        const customFields = row.querySelector('[data-custom-food]');
        const customName = row.querySelector('input[name="custom_food_name"]');
        const customCategory = row.querySelector('input[name="custom_category"]');
        const referenceOutput = row.querySelector('[data-serving-reference]');
        const noteOutput = row.querySelector('[data-conversion-note]');
        const nutritionOutput = row.querySelector('[data-item-nutrition]');
        const quantity = Number(row.querySelector('[data-quantity-value]').value);
        const unit = row.querySelector('[data-quantity-unit]').value;

        customFields.hidden = !isCustom;
        customName.required = isCustom;
        customCategory.required = isCustom;
        if (recipeIdInput) {
            recipeIdInput.value = isRecipe ? `recipe:${select.value.split(':')[1]}` : '';
        }
        if (recipePreview) {
            if (isRecipe) {
                const category = option.dataset.category || 'Recipe';
                const dietary = option.dataset.dietary || 'Classification not recorded';
                const calories = option.dataset.calories;
                const previewItems = [
                    `${category}`,
                    `${dietary}`,
                    calories !== '' ? `${calories} kcal per serving` : 'Calories not recorded'
                ];
                recipePreview.hidden = false;
                recipePreview.replaceChildren();
                if (option.dataset.image) {
                    const image = document.createElement('img');
                    image.src = option.dataset.image;
                    image.alt = '';
                    recipePreview.appendChild(image);
                }
                const previewText = document.createElement('div');
                const name = document.createElement('strong');
                name.textContent = option.textContent.split(' · Recipe')[0].trim();
                const details = document.createElement('span');
                details.textContent = previewItems.join(' · ');
                const nutrition = document.createElement('small');
                nutrition.textContent = `Protein ${option.dataset.protein || '—'} g · Carbohydrates ${option.dataset.carbohydrates || '—'} g · Fat ${option.dataset.fat || '—'} g · Fibre ${option.dataset.fiber || '—'} g`;
                previewText.append(name, details, nutrition);
                recipePreview.appendChild(previewText);
            } else {
                recipePreview.hidden = true;
                recipePreview.replaceChildren();
            }
        }
        referenceOutput.textContent = '';
        nutritionOutput.replaceChildren();

        if (isCustom) {
            noteOutput.textContent = 'Nutrition data unavailable for foods not matched to the food database.';
            return null;
        }
        if (!option || !select.value) {
            noteOutput.textContent = 'Choose a food to view its serving reference and nutrition preview.';
            return null;
        }
        const food = {
            servingReference: option.dataset.foodServingReference || '',
            calories: option.dataset.calories,
            protein: option.dataset.protein,
            carbohydrates: option.dataset.carbohydrates,
            fat: option.dataset.fat,
            fiber: option.dataset.fiber,
            sugar: option.dataset.sugar,
            quality: option.dataset.quality || ''
        };
        if (food.servingReference) {
            referenceOutput.textContent = `Food database serving reference: ${food.servingReference}`;
        }
        if (!Number.isFinite(quantity) || quantity <= 0) {
            noteOutput.textContent = 'Enter a quantity to preview this item.';
            return null;
        }
        if (isRecipe) {
            if (unit !== 'serving') {
                noteOutput.textContent = 'Recipe nutrition is calculated per serving. Choose Servings.';
                return null;
            }
            const totals = {};
            for (const [key] of nutrientFields) {
                const perServing = Number(option.dataset[key]);
                totals[key] = option.dataset[key] !== '' && Number.isFinite(perServing)
                    ? perServing * quantity
                    : null;
            }
            if (Object.values(totals).every((value) => value === null)) {
                noteOutput.textContent = 'Nutrition data unavailable because this recipe has no recorded nutrient values.';
                return null;
            }
            const fragment = document.createDocumentFragment();
            for (const [key, label, nutrientUnit] of nutrientFields) {
                if (totals[key] === null) continue;
                const value = document.createElement('span');
                value.textContent = `${label} ${totals[key].toFixed(1)} ${nutrientUnit}`;
                fragment.appendChild(value);
            }
            nutritionOutput.appendChild(fragment);
            noteOutput.textContent = 'Calculated from the recipe serving basis.';
            return totals;
        }
        const converted = quantityInGrams(food, quantity, unit);
        if (!converted) {
            noteOutput.textContent = 'Nutrition data unavailable for this unit. Enter grams or use a food-specific serving reference.';
            return null;
        }
        const totals = {};
        for (const [key] of nutrientFields) {
            const per100 = Number(food[key]);
            totals[key] = food[key] !== '' && Number.isFinite(per100)
                ? per100 * converted.grams / 100
                : null;
        }
        if (Object.values(totals).every((value) => value === null)) {
            noteOutput.textContent = 'Nutrition data unavailable because this food has no recorded nutrient values.';
            return null;
        }
        const fragment = document.createDocumentFragment();
        for (const [key, label, nutrientUnit] of nutrientFields) {
            if (totals[key] === null) continue;
            const value = document.createElement('span');
            value.textContent = `${label} ${totals[key].toFixed(1)} ${nutrientUnit}`;
            fragment.appendChild(value);
        }
        nutritionOutput.appendChild(fragment);
        const notes = [];
        if (converted.approximate || /approx|estimate/i.test(food.quality)) {
            notes.push('Approximate conversion/data');
        } else {
            notes.push('Calculated from stored per-100 g data');
        }
        if (Object.values(totals).some((value) => value === null)) {
            notes.push('Some nutrients unavailable');
        }
        noteOutput.textContent = notes.join(' · ');
        return totals;
    };

    const updateMealPreview = () => {
        const totals = Object.fromEntries(nutrientFields.map(([key]) => [key, 0]));
        const nutrientCounts = Object.fromEntries(nutrientFields.map(([key]) => [key, 0]));
        let knownItems = 0;
        let unavailableItems = 0;
        foodList.querySelectorAll('[data-meal-item]').forEach((row) => {
            const selected = row.querySelector('[data-food-select]').value;
            const amount = row.querySelector('[data-quantity-value]').value;
            if (!selected && !amount) return;
            const item = showNutrition(row);
            if (!item) {
                unavailableItems += 1;
                return;
            }
            knownItems += 1;
            for (const [key] of nutrientFields) {
                if (item[key] === null) continue;
                totals[key] += item[key];
                nutrientCounts[key] += 1;
            }
        });
        if (!knownItems) {
            liveTotal.textContent = unavailableItems
                ? 'Nutrition data unavailable for one or more entered items.'
                : 'Nutrition preview appears when supported values are available.';
            return;
        }
        const displayed = nutrientFields
            .filter(([key]) => nutrientCounts[key] > 0)
            .map(([key, label, unit]) => `${label} ${totals[key].toFixed(1)} ${unit}`)
            .join(' · ');
        const isPartial = unavailableItems > 0
            || nutrientFields.some(([key]) => nutrientCounts[key] < knownItems);
        liveTotal.textContent = isPartial
            ? `Known-item preview: ${displayed}. Some item or nutrient data is unavailable; total is partial.`
            : `Estimated meal preview: ${displayed}.`;
    };

    const setupFoodSearch = (row) => {
        const searchInput = row.querySelector('[data-food-search]');
        const select = row.querySelector('[data-food-select]');
        if (!searchInput || !select) return;
        searchInput.required = true;
        select.required = false;
        select.closest('label').hidden = true;
    };

    const syncFoodSearch = (searchInput) => {
        const row = searchInput.closest('[data-meal-item]');
        const select = row.querySelector('[data-food-select]');
        const recipeIdInput = row.querySelector('[data-recipe-id]');
        const entered = searchInput.value.trim();
        const match = Array.from(select.options).find(
            (option) => option.value && option.textContent.trim() === entered
        );
        select.value = match ? match.value : '';
        if (recipeIdInput) {
            recipeIdInput.value = match?.dataset.itemType === 'recipe'
                ? `recipe:${match.value.split(':')[1]}`
                : '';
        }
        if (match?.dataset.itemType === 'recipe') {
            row.querySelector('[data-quantity-unit]').value = 'serving';
        }
    };

    foodList.querySelectorAll('[data-meal-item]').forEach(setupFoodSearch);
    foodList.addEventListener('input', (event) => {
        if (event.target.matches('[data-food-search]')) {
            syncFoodSearch(event.target);
        }
        updateMealPreview();
    });
    foodList.addEventListener('change', (event) => {
        if (event.target.matches('[data-food-select]')) {
            const row = event.target.closest('[data-meal-item]');
            const searchInput = row.querySelector('[data-food-search]');
            const recipeIdInput = row.querySelector('[data-recipe-id]');
            const option = event.target.selectedOptions[0];
            searchInput.value = option.textContent.trim();
            if (recipeIdInput) {
                recipeIdInput.value = option.dataset.itemType === 'recipe'
                    ? `recipe:${option.value.split(':')[1]}`
                    : '';
            }
            if (option.dataset.itemType === 'recipe') {
                row.querySelector('[data-quantity-unit]').value = 'serving';
            }
        }
        updateMealPreview();
    });
    foodList.addEventListener('click', (event) => {
        const removeButton = event.target.closest('[data-remove-food]');
        if (!removeButton) return;
        const rows = foodList.querySelectorAll('[data-meal-item]');
        if (rows.length <= 1) {
            const row = removeButton.closest('[data-meal-item]');
            row.querySelector('[data-food-select]').value = '';
            row.querySelector('[data-food-search]').value = '';
            row.querySelector('[data-quantity-value]').value = '';
            row.querySelector('[data-quantity-unit]').value = 'g';
            row.querySelector('input[name="custom_food_name"]').value = '';
            row.querySelector('input[name="custom_category"]').value = '';
            row.querySelector('input[name="legacy_quantity_reference"]').value = '';
        } else {
            removeButton.closest('[data-meal-item]').remove();
        }
        updateMealPreview();
    });
    addFoodButton.addEventListener('click', () => {
        foodList.appendChild(rowTemplate.content.cloneNode(true));
        setupFoodSearch(foodList.lastElementChild);
        updateMealPreview();
    });
    updateMealPreview();
});

document.querySelectorAll('.quiz-option').forEach((option) => {
    option.addEventListener('change', () => {
        const group = option.closest('fieldset');
        group.querySelectorAll('.quiz-option').forEach((item) => item.classList.remove('selected'));
        option.classList.add('selected');
    });
});

document.querySelectorAll('[data-print-recipe]').forEach((button) => {
    button.addEventListener('click', () => window.print());
});

document.querySelectorAll('[data-recipe-assistant]').forEach((assistant) => {
    const servingSelect = assistant.querySelector('[data-serving-select]');
    const customServings = assistant.querySelector('[data-custom-servings]');
    const totalNutrition = assistant.querySelector('[data-total-nutrition]');
    const baseServings = Number(assistant.dataset.baseServings) || 1;
    const requestedServings = Math.min(Math.max(Number(assistant.dataset.requestedServings) || baseServings, 1), 100);
    let servings = requestedServings;

    if (servingSelect) {
        if (Array.from(servingSelect.options).some((option) => option.value === String(requestedServings))) {
            servingSelect.value = String(requestedServings);
        } else {
            servingSelect.value = 'custom';
            customServings.hidden = false;
            customServings.value = String(requestedServings);
        }
    }

    const roundedQuantity = (value, unit) => {
        const smallUnits = ['cup', 'cups', 'tsp', 'tbsp', 'pinch', 'pinches'];
        const countUnits = ['piece', 'pieces', 'clove', 'cloves', 'leaf', 'leaves', 'sprig', 'sprigs'];
        const normalizedUnit = unit.toLowerCase();
        const increment = smallUnits.includes(normalizedUnit) ? 0.25
            : countUnits.includes(normalizedUnit) ? 0.5
                : ['g', 'ml'].includes(normalizedUnit) ? 1
                    : 0.01;
        const rounded = Math.round(value / increment) * increment;
        return Number.isInteger(rounded) ? String(rounded) : String(rounded).replace(/0+$/, '').replace(/\.$/, '');
    };

    const displayUnit = (amount, unit) => {
        const singularPlural = {
            piece: ['piece', 'pieces'], pieces: ['piece', 'pieces'],
            cup: ['cup', 'cups'], cups: ['cup', 'cups'],
            clove: ['clove', 'cloves'], cloves: ['clove', 'cloves'],
            leaf: ['leaf', 'leaves'], leaves: ['leaf', 'leaves'],
            sprig: ['sprig', 'sprigs'], sprigs: ['sprig', 'sprigs'],
            pinch: ['pinch', 'pinches'], pinches: ['pinch', 'pinches']
        };
        const forms = singularPlural[unit.toLowerCase()];
        return forms ? forms[Number(amount) === 1 ? 0 : 1] : unit;
    };

    const scaledMetric = (text, factor) => {
        const match = text.match(/(\d+(?:\.\d+)?)/);
        if (!match) return text;
        const unit = text.slice(match.index + match[1].length).match(/^\s*(cups?|pieces?)\b/i);
        const amount = roundedQuantity(Number(match[1]) * factor, unit ? unit[1] : 'g');
        return text.slice(0, match.index) + amount + text.slice(match.index + match[1].length);
    };

    const scaleStepAmounts = (text, factor) => text.replace(
        /(\d+\s+\d+\/\d+|\d+\/\d+|\d+(?:\.\d+)?|[¼½¾⅓⅔⅛⅜⅝⅞])\s+(g|kg|ml|l|tsp|tbsp|cups?|pieces?|cloves?|leaf|leaves|sprigs?|pinches?|medium|small|large)\b/gi,
        (_match, amount, unit) => {
            const fractions = { '¼': 0.25, '½': 0.5, '¾': 0.75, '⅓': 1 / 3, '⅔': 2 / 3, '⅛': 0.125, '⅜': 0.375, '⅝': 0.625, '⅞': 0.875 };
            const mixed = amount.match(/^(\d+)\s+(\d+)\/(\d+)$/);
            const fraction = amount.match(/^(\d+)\/(\d+)$/);
            const value = mixed
                ? Number(mixed[1]) + Number(mixed[2]) / Number(mixed[3])
                : fraction
                    ? Number(fraction[1]) / Number(fraction[2])
                    : fractions[amount] || Number(amount);
            const scaled = roundedQuantity(value * factor, unit);
            return `${scaled} ${displayUnit(Number(scaled), unit)}`;
        }
    );

    const updateServings = () => {
        const factor = servings / baseServings;
        assistant.querySelectorAll('[data-ingredient-quantity]').forEach((quantity) => {
            const amount = quantity.dataset.quantity;
            const unit = quantity.dataset.unit;
            if (amount === '' || unit === '') return;
            const estimatePrefix = quantity.dataset.approximate === '1' ? 'Approx. ' : '';
            const scaledAmount = roundedQuantity(Number(amount) * factor, unit);
            quantity.textContent = `${estimatePrefix}${scaledAmount} ${displayUnit(scaledAmount, unit)}`;
            const metric = quantity.parentElement.parentElement.querySelector('[data-ingredient-metric]');
            if (metric) metric.textContent = scaledMetric(metric.dataset.original, factor);
        });
        assistant.querySelectorAll('[data-step-ingredients]').forEach((ingredients) => {
            ingredients.textContent = scaleStepAmounts(ingredients.dataset.original, factor);
        });
        assistant.querySelectorAll('[data-cooking-instruction]').forEach((instruction) => {
            instruction.textContent = scaleStepAmounts(instruction.dataset.originalInstruction, factor);
        });
        const nutrition = assistant.querySelector('[data-nutrition]');
        const values = ['Calories', 'Protein', 'Carbohydrates', 'Fat', 'Fibre'].map((label) => {
            const keys = { Calories: 'calories', Protein: 'protein', Carbohydrates: 'carbohydrates', Fat: 'fat', Fibre: 'fibre' };
            return [label, nutrition.dataset[keys[label]]];
        }).filter(([, value]) => value !== '' && Number.isFinite(Number(value)));
        totalNutrition.textContent = values.length
            ? values.map(([label, value]) => `${label}: ${Math.round(Number(value) * servings * 10) / 10}`).join(' · ')
            : 'No nutritional values recorded.';
    };

    servingSelect.addEventListener('change', () => {
        customServings.hidden = servingSelect.value !== 'custom';
        servings = servingSelect.value === 'custom' ? Number(customServings.value) : Number(servingSelect.value);
        updateServings();
    });
    customServings.addEventListener('input', () => {
        servings = Math.min(Math.max(Number(customServings.value) || 1, 1), 100);
        updateServings();
    });
    assistant.querySelectorAll('[data-ingredient-metric]').forEach((metric) => {
        metric.dataset.original = metric.textContent;
    });
    assistant.querySelectorAll('[data-step-ingredients]').forEach((ingredients) => {
        ingredients.dataset.original = ingredients.textContent;
    });
    if (Array.from(servingSelect.options).some((option) => option.value === String(servings))) {
        servingSelect.value = String(servings);
    } else {
        servingSelect.value = 'custom';
        customServings.hidden = false;
        customServings.value = String(servings);
    }
    updateServings();
});

document.querySelectorAll('[data-admin-step-list]').forEach((list) => {
    const form = list.closest('form');
    const template = form.querySelector('[data-step-template]');
    const addButton = form.querySelector('[data-add-step]');

    const updateStepNumbers = () => {
        list.querySelectorAll('.admin-step-card legend').forEach((legend, index) => {
            legend.textContent = `Cooking step ${index + 1}`;
        });
        list.querySelectorAll('[data-remove-step]').forEach((button) => {
            button.disabled = list.querySelectorAll('.admin-step-card').length === 1;
        });
    };

    addButton.addEventListener('click', () => {
        list.appendChild(template.content.cloneNode(true));
        updateStepNumbers();
    });
    list.addEventListener('click', (event) => {
        const removeButton = event.target.closest('[data-remove-step]');
        if (removeButton && list.querySelectorAll('.admin-step-card').length > 1) {
            removeButton.closest('.admin-step-card').remove();
            updateStepNumbers();
        }
    });
    updateStepNumbers();
});

document.querySelectorAll('[data-fasting-planner]').forEach((planner) => {
    const settings = planner.querySelector('[data-fasting-settings]');
    const fastStart = planner.querySelector('[data-fast-start]');
    const eatingStart = planner.querySelector('[data-eating-start-input]');
    const eatingEnd = planner.querySelector('[data-eating-end-input]');
    const durationPreview = planner.querySelector('[data-duration-preview]');
    const reminderToggle = settings.querySelector('[name="reminders_enabled"]');
    const reminderOptions = settings.querySelector('[data-reminder-options]');
    const presets = {
        '12:12': { fasting_start: '20:00', eating_start: '08:00', eating_end: '20:00' },
        '14:10': { fasting_start: '19:00', eating_start: '09:00', eating_end: '19:00' },
        '16:8': { fasting_start: '18:00', eating_start: '10:00', eating_end: '18:00' }
    };

    const minutes = (value) => {
        const match = /^([01]\d|2[0-3]):([0-5]\d)$/.exec(value || '');
        return match ? Number(match[1]) * 60 + Number(match[2]) : null;
    };
    const duration = (start, end) => {
        const from = minutes(start);
        const to = minutes(end);
        return from === null || to === null ? null : (to - from + 1440) % 1440;
    };
    const durationLabel = (value) => value === null
        ? '—'
        : `${Math.floor(value / 60)}h ${String(value % 60).padStart(2, '0')}m`;
    const selectedSchedule = () => settings.querySelector('[name="schedule_name"]:checked').value;
    const updateScheduleFields = (applyPreset) => {
        const schedule = selectedSchedule();
        if (applyPreset && presets[schedule]) {
            fastStart.value = presets[schedule].fasting_start;
            eatingStart.value = presets[schedule].eating_start;
            eatingEnd.value = presets[schedule].eating_end;
        }
        const editable = schedule === 'Custom';
        [fastStart, eatingStart, eatingEnd].forEach((input) => {
            input.readOnly = !editable;
            input.disabled = schedule === 'Normal Eating';
        });
        settings.querySelectorAll('[data-schedule-card]').forEach((card) => {
            card.classList.toggle('selected', card.dataset.scheduleName === schedule);
        });
        const fastingDuration = duration(fastStart.value, eatingStart.value);
        const eatingDuration = duration(eatingStart.value, eatingEnd.value);
        const aligned = fastStart.value === eatingEnd.value;
        durationPreview.textContent = schedule === 'Normal Eating'
            ? 'Normal Eating: no fasting or eating-window target.'
            : `Fasting: ${durationLabel(fastingDuration)} · Eating: ${durationLabel(eatingDuration)}${aligned ? '' : ' · Fasting start must match eating-window close.'}`;
        reminderOptions.hidden = !reminderToggle.checked;
        reminderToggle.disabled = schedule === 'Normal Eating';
        reminderOptions.querySelectorAll('input').forEach((input) => {
            input.disabled = !reminderToggle.checked || schedule === 'Normal Eating';
        });
    };

    settings.querySelectorAll('[name="schedule_name"]').forEach((radio) => {
        radio.addEventListener('change', () => updateScheduleFields(true));
    });
    [fastStart, eatingStart, eatingEnd].forEach((input) => {
        input.addEventListener('input', () => updateScheduleFields(false));
    });
    reminderToggle.addEventListener('change', () => updateScheduleFields(false));
    settings.addEventListener('submit', (event) => {
        if (selectedSchedule() === 'Custom' && fastStart.value !== eatingEnd.value) {
            event.preventDefault();
            fastStart.setCustomValidity('Fasting must start when the eating window ends.');
            fastStart.reportValidity();
            fastStart.addEventListener('input', () => fastStart.setCustomValidity(''), { once: true });
            return;
        }
        if (reminderToggle.checked && 'Notification' in window && Notification.permission === 'default') {
            Notification.requestPermission();
        }
    });
    updateScheduleFields(false);

    const elapsedOutput = planner.querySelector('[data-fast-elapsed]');
    if (elapsedOutput && planner.dataset.sessionStarted) {
        const startedAt = new Date(planner.dataset.sessionStarted);
        const plannedMinutes = Number(planner.dataset.sessionPlanned);
        const remainingOutput = planner.querySelector('[data-fast-remaining]');
        const progressOutput = planner.querySelector('[data-fast-progress]');
        const statusOutputs = [
            planner.querySelector('[data-live-fast-status]'),
            planner.querySelector('[data-fasting-status]')
        ];
        const timerTick = () => {
            const elapsed = Math.max(0, Math.floor((Date.now() - startedAt.getTime()) / 60000));
            const remaining = Math.max(0, plannedMinutes - elapsed);
            elapsedOutput.textContent = durationLabel(elapsed);
            remainingOutput.textContent = durationLabel(remaining);
            const progress = Math.min(100, Math.round(elapsed * 100 / Math.max(1, plannedMinutes)));
            progressOutput.style.width = `${progress}%`;
            progressOutput.parentElement.setAttribute('aria-valuenow', String(progress));
            const label = elapsed >= plannedMinutes ? 'Fasting Completed' : 'Fasting in Progress';
            statusOutputs.forEach((output) => {
                if (output) output.textContent = label;
            });
        };
        timerTick();
        window.setInterval(timerTick, 1000);
    }

    if (planner.dataset.reminders !== 'true'
        || planner.dataset.schedule === 'Normal Eating'
        || !('Notification' in window)) return;
    const reminderTypes = [
        ['reminder-open', planner.dataset.reminderOpen, planner.dataset.eatingStart, 'Eating window is opening'],
        ['reminder-close', planner.dataset.reminderClose, planner.dataset.eatingEnd, 'Eating window is closing'],
        ['reminder-fast-start', planner.dataset.reminderFastStart, planner.dataset.fastingStart, 'Your planned fasting window is starting'],
        ['reminder-fast-complete', planner.dataset.reminderFastComplete, planner.dataset.eatingStart, 'Your planned fasting duration is complete']
    ];
    const sendReminder = () => {
        if (Notification.permission !== 'granted') return;
        const now = new Date();
        const today = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;
        const currentTime = `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;
        reminderTypes.forEach(([key, enabled, time, message]) => {
            const storageKey = `nutricircle-${key}-${today}-${time}`;
            if (enabled !== 'true' || time !== currentTime || localStorage.getItem(storageKey)) return;
            new Notification('NutriCircle tracker reminder', { body: message });
            localStorage.setItem(storageKey, 'sent');
        });
    };
    sendReminder();
    window.setInterval(sendReminder, 30000);
});

document.querySelectorAll('[data-dynamic-quiz]').forEach((form) => {
    const steps = Array.from(form.querySelectorAll('[data-quiz-step]'));
    if (!steps.length) return;
    const previous = form.querySelector('[data-quiz-previous]');
    const next = form.querySelector('[data-quiz-next]');
    const progress = form.querySelector('[data-quiz-progress]');
    const progressLabel = form.querySelector('[data-quiz-progress-label]');
    const answeredLabel = form.querySelector('[data-quiz-answered-label]');
    let activeIndex = 0;

    const isAnswered = (step) => {
        const checked = step.querySelector('input[type="radio"]:checked');
        const text = step.querySelector('textarea');
        return Boolean(checked || (text && text.value.trim()));
    };

    const update = () => {
        steps.forEach((step, index) => {
            step.hidden = index !== activeIndex;
        });
        previous.disabled = activeIndex === 0;
        next.hidden = activeIndex === steps.length - 1;
        progressLabel.textContent = `Question ${activeIndex + 1} of ${steps.length}`;
        const answered = steps.filter(isAnswered).length;
        answeredLabel.textContent = `${answered} answered`;
        progress.setAttribute('aria-valuenow', String(activeIndex + 1));
        progress.querySelector('span').style.width = `${((activeIndex + 1) / steps.length) * 100}%`;
    };

    previous.addEventListener('click', () => {
        activeIndex = Math.max(0, activeIndex - 1);
        update();
    });
    next.addEventListener('click', () => {
        activeIndex = Math.min(steps.length - 1, activeIndex + 1);
        update();
    });
    form.addEventListener('input', update);
    form.addEventListener('change', update);
    update();
});

if (window.lucide) {
    window.lucide.createIcons();
}
