// The food-preference inputs, shared by sign-up and the profile dialog.
const DIETS = { veg: 'Vegetarian', jain: 'Jain', eggetarian: 'Eggetarian', nonveg: 'Non-vegetarian' }
const CITIES = ['Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Pune', 'Chennai']
const ALLERGENS = {
  peanut: 'Peanut', tree_nut: 'Tree nuts', dairy: 'Dairy', gluten: 'Gluten', soy: 'Soy', egg: 'Egg', shellfish: 'Shellfish',
}
export const dietName = (diet) => DIETS[diet]
export const allergenName = (allergen) => ALLERGENS[allergen] ?? allergen

export const inputStyle = 'mt-1 h-11 w-full rounded-lg border border-line bg-white px-3 text-base'

export default function ProfileFields({ form, setForm }) {
  const set = (field) => (event) => setForm({ ...form, [field]: event.target.value })
  const toggleAllergen = (a) =>
    setForm({ ...form, allergens: form.allergens.includes(a) ? form.allergens.filter((x) => x !== a) : [...form.allergens, a] })

  return (
    <>
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="text-sm font-medium">Name
          <input id="name" className={inputStyle} value={form.name} onChange={set('name')} autoComplete="name" />
        </label>
        <label className="text-sm font-medium">City
          <select id="city" className={inputStyle} value={form.city} onChange={set('city')}>
            {CITIES.map((c) => <option key={c}>{c}</option>)}
          </select>
        </label>
      </div>
      <label className="text-sm font-medium">Delivery address
        <input id="address" className={inputStyle} value={form.address} onChange={set('address')} autoComplete="street-address" />
      </label>
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="text-sm font-medium">Diet
          <select id="diet" className={inputStyle} value={form.diet} onChange={set('diet')}>
            {Object.entries(DIETS).map(([key, name]) => <option key={key} value={key}>{name}</option>)}
          </select>
        </label>
        <label className="text-sm font-medium">Usual budget (₹)
          <input id="budget" type="number" min="0" className={inputStyle} value={form.budget} onChange={set('budget')} />
        </label>
      </div>
      <fieldset>
        <legend className="text-sm font-medium">Allergies</legend>
        <div className="mt-2 flex flex-wrap gap-2">
          {Object.entries(ALLERGENS).map(([key, name]) => {
            const on = form.allergens.includes(key)
            return (
              <button key={key} type="button" aria-pressed={on} onClick={() => toggleAllergen(key)}
                className={`min-h-10 rounded-full border px-4 text-sm font-medium ${on ? 'border-chilli bg-chilli text-white' : 'border-line hover:border-muted'}`}>
                {name}
              </button>
            )
          })}
        </div>
      </fieldset>
    </>
  )
}
