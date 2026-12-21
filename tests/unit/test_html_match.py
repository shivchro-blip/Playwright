"""From HTML against the existing page objects: what counts as a positional locator, the step's values and names."""
from webapp.services import html_page as hp
from webapp.services.html_match import Existing, compose, existing_value, fragile, is_forward


def test_a_locator_held_by_its_place_in_the_page_is_fragile():
    for loc in ("#app > main > div > div:nth-child(2) > label", "div:nth-of-type(3) input",
                "xpath=/html/body/div[2]/form", "//div[3]/div[2]/input", "main > form > div > input"):
        assert fragile({"locator": loc}), loc
    for loc in ("label[for='Q3_no']", "id=saveAndContinueBtn", "app-grid .k-grid >> tr", "#fees > .k-grid",
                "xpath=(//label[normalize-space()='Status'])[1]/following::input[1]"):
        assert not fragile({"locator": loc}), loc


def test_an_existing_field_is_clicked_or_left_to_its_autogen_else_keeps_the_built_value():
    assert existing_value({"type": "button", "autoGen": "click"}) == "click"
    assert existing_value({"type": "select", "autoGen": "convictedOfFelony"}, "1") is None
    assert existing_value({"type": "select"}, "1") == "1"


def test_a_button_that_moves_on_is_known_by_its_name_or_locator():
    phrases = ["save & continue", "next", "submit"]
    assert is_forward(Existing("P", "saveAndContinue", {"locator": "id=x", "type": "button"}), phrases)
    assert is_forward(Existing("P", "go", {"locator": "#nextBtn", "type": "button"}), phrases)
    assert not is_forward(Existing("P", "back", {"locator": "#backBtn", "type": "button"}), phrases)
    assert not is_forward(Existing("P", "nextDate", {"locator": "#nextDate", "type": "text"}), phrases)


def test_the_step_uses_the_existing_names_and_the_pages_own_button_replaces_the_common_action():
    d = hp.build("""<h1 class="page-header">Questions</h1>
        <label for="q1">Convicted?</label><select id="q1" name="Q1" required>
        <option value="">Select</option><option value="1">No</option></select>
        <input id="notes" name="Notes" required><label for="notes">Notes</label>
        <button type="submit">Save &amp; Continue</button>""")
    built = {f.cfg["locator"]: f.name for f in d.fields}
    q1, notes = built["select[name='Q1']"], built["input[name='Notes']"]
    existing = {q1: Existing("P", "appInfoQuestion1", {"type": "select", "autoGen": "convictedOfFelony"})}
    save = Existing("P", "saveAndContinue", {"locator": "id=saveBtn", "type": "button"})
    steps = compose(d, "P", None, {notes: "notesBox"}, existing, [(save, True)])
    # Notes has no rule to fill it, so the step leaves it out (the dialog's notes say so)
    assert steps == [{"screen": "P", "formData": {"appInfoQuestion1": None, "saveAndContinue": "click"}}]
    assert compose(d, "P", None, {}, existing, [])[-1] == {"commonAction": d.common_action}
