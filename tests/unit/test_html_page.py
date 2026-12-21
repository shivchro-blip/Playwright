"""Page from HTML: sample pages built like the OPA site (tests/unit/fixtures/sample_pages.html, made-up content)
must give what a person wrote by hand."""
import json

import pytest

from webapp.services import html_page as hp
from tests.unit.sample_pages import sample
from webapp.services import page_conventions as pc



def page(name: str) -> hp.PageDraft:
    return hp.build(sample(name))


def by_name(draft: hp.PageDraft) -> dict[str, hp.FieldDraft]:
    return {f.name: f for f in draft.fields}


def test_yes_no_questions_are_two_label_clicks_named_from_the_sites_id():
    fields = by_name(page("consent_statements"))
    assert fields["HasBalance_Yes"].cfg == {
        "locator": "[data-attributeid='LSI_ACM_HasBalance'] label[for^='boolRadioY_']", "type": "click"}
    assert fields["HasBalance_No"].cfg == {
        "locator": "[data-attributeid='LSI_ACM_HasBalance'] label[for^='boolRadioN_']", "type": "click"}


def test_checkboxes_are_clicked_through_their_label():
    fields = by_name(page("consent_statements"))
    assert fields["AttestApplicant"].cfg == {
        "locator": "[data-attributeid='LSI_ACM_AttestApplicant'] label.checkbox_label", "type": "click"}


def test_a_date_picker_is_typed_key_by_key_and_gets_a_date_rule():
    cfg = by_name(page("company_details"))["AgentDate"].cfg
    assert cfg == {"locator": "[data-attributeid='LSI_ACM_AgentDate'] input", "type": "text", "typeKeys": True,
                   "autoGen": "getDateBetween(-30, 0, '%m/%d/%Y')"}


def test_a_split_ssn_is_three_fields_typed_key_by_key():
    fields = by_name(page("person_details"))
    area, group, serial = (fields[f"PersonSSN{n}"].cfg for n in ("Area", "Group", "Serial"))
    assert area == {"locator": "[data-attributeid='CDI_PersonSSN'] input[name$='-ssn1']", "type": "text",
                    "typeKeys": True, "autoGen": "getIntBetween(101, 666)"}
    assert group["locator"].endswith("input[name$='-ssn2']") and group["autoGen"] == "getIntBetween(11, 99)"
    assert serial["locator"].endswith("input[name$='-ssn3']") and serial["autoGen"] == "getIntBetween(1001, 9999)"


def test_a_date_in_three_selects_is_told_apart_by_each_selects_own_class():
    fields = by_name(page("person_details"))
    assert fields["PersonDOBYear"].cfg == {"locator": "[data-attributeid='CDI_PersonDOB'] select.dmyyear",
                                           "type": "select", "autoGen": "getIntBetween(1960, 2006)"}
    assert fields["PersonDOBMonth"].cfg["locator"].endswith("select.dmymonth")
    assert fields["PersonDOBDay"].cfg["locator"].endswith("select.dmyday")


def test_an_upload_is_the_visible_choose_a_file_label_and_its_hidden_helpers_are_not_fields():
    fields = by_name(page("membership"))
    assert fields["MembershipDocUpload"].cfg == {
        "locator": "[data-attributeid='LSI_ACM_MembershipDoc_Upload'] label.fileUpload_button",
        "type": "fileChooserDocument", "autoGen": "document"}
    assert not [n for n in fields if n.startswith("MembershipDocUpload") and n != "MembershipDocUpload"]


def test_radio_options_are_one_field_each_found_by_their_value():
    fields = by_name(page("membership"))
    assert fields["MembershipType_WithinTheRegion"].cfg == {
        "locator": "[data-attributeid='LSI_ACM_MembershipType'] input[value='MEM_INREGION'] + label.radio_label",
        "type": "click"}
    assert fields["MembershipType_OutsideTheRegion"].kind == "option"


def test_a_table_of_records_is_one_field_that_picks_a_row_by_its_text():
    cfg = by_name(page("signer_table"))["SignerID"].cfg
    assert cfg == {"locator": "[data-attributeid='LSI_ACM_Signer_ID'] "
                              "tr:has(label:has-text('{value}')) label.radio_label", "type": "click"}


def test_autogen_rules_come_from_the_label_and_the_placeholder():
    fields = by_name(page("company_details"))
    assert fields["AgentEmail"].cfg["autoGen"] == "email"
    assert fields["AgentPhone"].cfg["autoGen"] == "phone"
    assert fields["ParentAdd1"].cfg["autoGen"] == "addressLine1"
    assert fields["ParentAddCity"].cfg["autoGen"] == "city"
    assert fields["ParentName"].cfg["autoGen"] == "legalNameInc"
    assert fields["ParentIDNum"].cfg["autoGen"] == "getIntBetween(100000000, 1000000000)"  # no hyphen: digits only
    assert fields["AgentEin"].cfg["autoGen"] == "getIntBetween(100000000, 1000000000)"  # placeholder #########


def test_an_ein_with_a_hyphenated_placeholder_gets_the_hyphenated_rule():
    html = ('<div data-attributeid="LSI_AB_Ein" class="rn_OpaControl required"><label for="e">EIN</label>'
            '<input id="e" type="text" name="e" placeholder="##-#######"></div>')
    assert hp.build(html).fields[0].cfg["autoGen"] == "fein"


def test_an_optional_text_box_with_no_matching_rule_gets_no_rule():
    assert "autoGen" not in by_name(page("person_details"))["PersonMiddleInitial"].cfg


def test_selects_keep_their_options_and_skip_the_placeholder_ones():
    select = by_name(page("membership"))["MembershipRegion"]
    assert [v for v, _ in select.options] == ["N", "S", "E"]
    dob = by_name(page("person_details"))["PersonDOBYear"]
    assert dob.options == [("2026", "2026")]  # "YYYY" is a prompt, not a choice


def test_the_page_name_comes_from_the_heading_and_the_button_from_the_button_container():
    d = page("membership")
    assert d.page_name == "Membership" and d.common_action == "Save and continue"
    assert page("company_details").page_name == "CompanyDetails"


def test_a_page_without_buttons_says_so_and_uses_the_default_action():
    d = page("consent_statements")
    assert d.common_action == "Save and continue"
    assert any("no buttons" in n for n in d.notes)


def test_the_next_button_is_found_when_that_is_the_one_that_moves_on():
    html = ('<div data-attributeid="A" class="rn_OpaControl"><input type="text" name="a"></div>'
            '<div id="button-container"><a id="btnBack" class="btn">Back</a>'
            '<input id="btnNext" class="btn btn-primary" type="button" value="Next"></div>')
    d = hp.build(html)
    assert d.common_action == "Next"
    assert d.notes == []  # nothing left to decide except that the field has no rule (it is optional)


def test_what_the_page_hid_is_named_with_the_question_that_probably_reveals_it():
    assert page("company_details").reveals == {
        "HasParent": ["ParentName", "ParentIDNum", "ParentAdd1", "ParentAddCity"],
        "HasAgent": ["AgentEin", "AgentDate", "AgentEmail", "AgentPhone"]}
    # the questions in one hidden block are revealed together, not by each other
    assert page("consent_statements").reveals == {
        "HasBalance": ["BalanceOverdue", "BalancePlan"]}


def test_required_fields_no_rule_fits_are_listed_not_guessed():
    html = ('<div data-attributeid="LSI_AB_Widget" class="rn_OpaControl required"><label for="w">Widget colour</label>'
            '<input id="w" type="text" name="w" aria-required="true"></div>')
    d = hp.build(html)
    assert d.form_data() == {}
    assert any("Widget" in n and "no autoGen" in n for n in d.notes)


def test_a_list_with_add_new_links_is_reported_not_read():
    html = ('<div data-attributeid="LSI_AB_List" class="rn_OpaControl"><a class="btn add-new-instance" href="#">'
            'Add New</a></div>'
            '<div data-attributeid="LSI_AB_Name" class="rn_OpaControl"><input type="text" name="n"></div>')
    assert any("Add New" in n for n in hp.build(html).notes)


def test_the_main_step_answers_no_and_fills_what_the_page_requires_and_shows():
    d = page("company_details")
    assert d.steps() == [{"screen": "CompanyDetails",
                          "formData": {"HasParent_No": "click", "HasAgent_No": "click"}},
                         {"commonAction": "Save and continue"}]


def test_the_yes_step_answers_yes_and_fills_what_that_reveals_in_page_order():
    data = page("company_details").form_data(prefer="Yes", include_hidden=True)
    assert list(data) == ["HasParent_Yes", "ParentName", "ParentIDNum", "ParentAdd1", "ParentAddCity", "HasAgent_Yes",
                          "AgentEin", "AgentDate", "AgentEmail", "AgentPhone"]
    assert data["HasParent_Yes"] == "click" and data["ParentName"] is None


def test_a_question_is_answered_once_even_when_both_answers_are_chosen():
    d = page("consent_statements")
    data = d.form_data({"HasBalance_Yes", "HasBalance_No"}, prefer="No")
    assert data == {"HasBalance_Yes": "click"}  # the first in page order wins; the toggle picks one


def test_chosen_fields_are_used_as_they_are_including_optional_ones():
    d = page("consent_statements")
    data = d.form_data({"HasBalance_No", "AttestApplicant"})
    assert data == {"HasBalance_No": "click", "AttestApplicant": "click"}


def test_a_select_without_a_rule_takes_its_first_option_and_a_preselected_one_is_left_alone():
    html = ('<div data-attributeid="LSI_AB_State" class="rn_OpaControl required"><label for="s">State</label>'
            '<select id="s" name="s"><option value="">- Select One -</option><option value="NY" selected>New York'
            '</option><option value="CA">California</option></select></div>'
            '<div data-attributeid="LSI_AB_Kind" class="rn_OpaControl required"><label for="k">Kind</label>'
            '<select id="k" name="k"><option value="">- Select One -</option>'
            '<option value="A">A</option></select></div>')
    d = hp.build(html)
    assert d.form_data() == {"Kind": "A"}
    assert any("first option: Kind" in n for n in d.notes)


def test_the_page_json_has_only_what_the_framework_reads():
    fields = page("person_details").page_json()["fields"]
    assert set(fields["PersonSSNArea"]) == {"locator", "type", "typeKeys", "autoGen"}
    only = page("person_details").page_json(only={"PersonLastName"})
    assert list(only["fields"]) == ["PersonLastName"]


def test_nothing_in_the_html_says_so():
    d = hp.build("<p>nothing to fill in here</p>")
    assert d.fields == [] and any("No fields" in n for n in d.notes)


def test_a_page_with_no_site_id_attribute_is_located_by_name_then_id():
    html = ('<form><label for="q">Search</label><input id="q" name="q" type="text">'
            '<input id="input-83729104" type="text" name="r8d7a6b5c4e3f2a1b0c9d8e7f6a5b4c3d"></form>')
    d = hp.build(html)  # Generic profile: no container
    assert [f.cfg["locator"] for f in d.fields] == ["input[name='q']"]
    assert any("1 control(s)" in n for n in d.notes)  # the one with a generated name and id is left out


def test_duplicate_names_get_a_number():
    html = ('<div data-attributeid="LSI_AB_Name" class="rn_OpaControl"><input type="text" name="a"></div>'
            '<div data-attributeid="CDI_Name" class="rn_OpaControl"><input type="text" name="b"></div>')
    assert [f.name for f in hp.build(html).fields] == ["Name", "Name2"]


def test_untidy_html_is_read_without_failing():
    html = ('<div data-attributeid="LSI_AB_A" class="rn_OpaControl required"><label for=a>A name'
            '<input id=a type=text name=a aria-required=true><div><span>unclosed')
    assert hp.build(html).fields[0].cfg["locator"] == "[data-attributeid='LSI_AB_A'] input"


def test_the_opa_profile_is_chosen_when_the_html_looks_like_the_site():
    assert pc.detect('<div class="rn_OpaControl">')["name"] == "OPA"
    assert pc.detect("<form></form>")["name"] == "Generic"


def test_a_workspace_changes_the_conventions_per_system(tmp_path):
    (tmp_path / "Data").mkdir()
    (tmp_path / "Data" / "pageConventions.json").write_text(json.dumps({
        "*": {"required_class": "mandatory"},
        "ACME": {"autogen_by_label": [["\\bwidget\\b", "word"]]}}), encoding="utf-8")
    profile, notes = pc.load(tmp_path, "ACME", '<div class="rn_OpaControl">')
    assert notes == [] and profile["required_class"] == "mandatory"
    assert profile["autogen_by_label"] == [["\\bwidget\\b", "word"]]  # a list replaces the built-in list
    assert profile["id_attribute"] == "data-attributeid"  # the rest of the built-in profile is kept
    other, _ = pc.load(tmp_path, "OTHER", '<div class="rn_OpaControl">')
    assert other["required_class"] == "mandatory" and other["autogen_by_label"] != profile["autogen_by_label"]


@pytest.mark.parametrize("content, why", [
    ("{not json", "could not be read"),
    ("[1, 2]", "must be an object"),
    ('{"*": {"autogen_by_label": [["(unclosed", "name"]]}}', "not a valid regular expression"),
    ('{"*": {"autogen_by_label": "no"}}', "must be a list"),
])
def test_a_bad_conventions_file_falls_back_to_the_built_in_profile_and_says_why(tmp_path, content, why):
    (tmp_path / "Data").mkdir()
    (tmp_path / "Data" / "pageConventions.json").write_text(content, encoding="utf-8")
    profile, notes = pc.load(tmp_path, "ACME", '<div class="rn_OpaControl">')
    assert profile["name"] == "OPA" and profile["autogen_by_label"] == pc.GENERIC["autogen_by_label"]
    assert any(why in n for n in notes)


def test_unknown_keys_in_the_conventions_file_are_reported(tmp_path):
    (tmp_path / "Data").mkdir()
    (tmp_path / "Data" / "pageConventions.json").write_text('{"ACME": {"colour": "red"}}', encoding="utf-8")
    _, notes = pc.load(tmp_path, "ACME", "<form></form>")
    assert any("colour" in n for n in notes)


def test_a_custom_profile_changes_how_a_site_is_read():
    profile = pc.detect("<form></form>")
    profile.update(id_attribute="data-qa", required_class="req")
    html = '<div data-qa="Email" class="req"><label for="e">E-mail</label><input id="e" type="text" name="e"></div>'
    f = hp.build(html, profile).fields[0]
    assert f.cfg == {"locator": "[data-qa='Email'] input", "type": "text", "autoGen": "email"} and f.required


def test_html_nested_thousands_deep_is_refused_with_a_message_not_a_crash():
    html = "<div>" * 5000 + '<input type="text" name="deep">' + "</div>" * 5000
    with pytest.raises(hp.HtmlError, match="nested too deeply"):
        hp.build(html)


def test_the_dialog_renames_fields_in_a_step_without_touching_the_values():
    from webapp.ui.html_page_dialog import renamed
    assert renamed({"A_No": "click", "B": None, "C": "NY"}, {"A_No": "Taxed_No", "B": "Email"}) == \
        {"Taxed_No": "click", "Email": None, "C": "NY"}


ANGULAR_FORM = (
    '<app-root ng-version="21.0.0"><div class="col-4"><kendo-datepicker formcontrolname="birthDate" '
    'placeholder="MM/DD/YYYY"><kendo-dateinput><input id="datepicker-1" placeholder="MM/DD/YYYY" role="combobox">'
    '</kendo-dateinput><button aria-label="Toggle calendar"></button></kendo-datepicker></div>'
    '<label for="n">Notes</label><input formcontrolname="notes" id="n" type="text">'
    '<select name="licPermType"><option value="L">Licenses</option></select>'
    '<mat-checkbox><input type="checkbox" formcontrolname="agree" id="mat-mdc-checkbox-9-input">'
    '<label class="mdc-label" for="mat-mdc-checkbox-9-input">I agree</label></mat-checkbox>'
    '<input id="k-c0a611e9-9a02-4129-9a0d-2882bb85cb77" type="text">'
    '<button class="btn btn-primary">Next</button></app-root>')


def test_the_angular_profile_is_chosen_and_names_fields_by_formcontrolname():
    assert pc.detect('<app-root ng-version="21.0.0">')["name"] == "Angular"
    fields = by_name(hp.build(ANGULAR_FORM))
    assert fields["BirthDate"].cfg == {"locator": "[formcontrolname='birthDate'] input", "type": "text",
                                       "typeKeys": True, "autoGen": "getDateBetween(-30, 0, '%m/%d/%Y')"}
    assert fields["Notes"].cfg["locator"] == "[formcontrolname='notes']"  # the attribute is on the input itself


def test_a_control_that_is_its_own_container_is_not_searched_for_inside_itself():
    fields = by_name(hp.build(ANGULAR_FORM))
    assert fields["Agree"].cfg == {"locator": "[formcontrolname='agree']", "type": "checkbox"}
    assert fields["LicPermType"].cfg == {"locator": "select[name='licPermType']", "type": "select"}


def test_ids_the_libraries_generate_are_never_a_locator():
    d = hp.build(ANGULAR_FORM)
    assert not any("k-c0a611e9" in f.cfg["locator"] or "datepicker-1" in f.cfg["locator"] for f in d.fields)
    assert any("1 control(s)" in n for n in d.notes)


GRID = (
    '<kendo-grid class="k-grid"><div role="grid"><table><thead><tr role="row" aria-rowindex="1">'
    '<th role="columnheader" aria-colindex="1" aria-label="Select"></th>'
    '<th role="columnheader" aria-colindex="2" aria-label="ID"></th>'
    '<th role="columnheader" aria-colindex="3" aria-label="Submit Date"></th>'
    '<th role="columnheader" aria-colindex="4" aria-label="Actions"></th></tr>'
    '<tr class="k-filter-row" role="row" aria-rowindex="2">'
    '<td aria-colindex="1"><input type="checkbox" id="mat-mdc-checkbox-0-input"></td>'
    '<td aria-colindex="2" aria-label="ID Filter"><input id="k-1111aaaa-2222" type="text" aria-label="ID Filter"></td>'
    '<td aria-colindex="3" aria-label="Submit Date Filter"><kendo-datepicker><kendo-dateinput>'
    '<input id="datepicker-1" aria-label="Submit Date Filter"></kendo-dateinput></kendo-datepicker></td>'
    '<td aria-colindex="4"></td></tr></thead><tbody>'
    '<tr class="k-master-row" role="row" aria-rowindex="4">'
    '<td role="gridcell" aria-colindex="1"><input type="checkbox" id="mat-mdc-checkbox-1-input">'
    '<label class="mdc-label" for="mat-mdc-checkbox-1-input"></label></td>'
    '<td role="gridcell" aria-colindex="2"><a>NA-0100-23-221576</a></td>'
    '<td role="gridcell" aria-colindex="3">09/28/2023</td>'
    '<td role="gridcell" aria-colindex="4"><span title="Edit" class="grid-action-icons"></span></td></tr>'
    '</tbody></table></div></kendo-grid>')
GRID = '<app-root ng-version="21.0.0">' + GRID + '</app-root>'


def test_a_grid_gives_filters_cells_a_row_picker_and_its_action_icons():
    fields = by_name(hp.build(GRID))
    assert fields["IDFilter"].cfg == {
        "locator": ".k-grid [aria-rowindex='2'] [aria-colindex='2'] [aria-label='ID Filter']",
        "type": "text", "index": "0"}
    assert fields["SubmitDateFilter"].cfg["typeKeys"] is True  # a date picker component around the input
    assert fields["ID"].cfg == {"locator": ".k-grid [aria-rowindex='4'] [aria-colindex='2']", "type": "text",
                                "index": "0"}
    assert fields["SelectRow"].cfg == {"locator": ".k-grid tr:has(:text-is('{value}')) label.mdc-label",
                                       "type": "click", "index": "0"}
    assert fields["SelectRow"].kind == "row"
    # what is done to a row is found by a cell's exact text, as the hand-written pages do: "Edit": "DICT.InitAppID"
    assert fields["Edit"].cfg == {"locator": ".k-grid tr:has(:text-is('{value}')) [title='Edit']", "type": "button",
                                  "index": "0"}
    assert fields["IDLink"].cfg == {"locator": ".k-grid tr:has(:text-is('{value}')) [aria-colindex='2'] a",
                                    "type": "link", "index": "0"}


def test_grid_controls_are_not_read_a_second_time_as_form_fields():
    names = [f.name for f in hp.build(GRID).fields]
    assert not any(n.startswith("MatMdc") for n in names) and len(names) == len(set(names))


def test_a_grid_without_a_data_row_is_reported():
    empty = GRID[:GRID.index("<tbody>") + 7] + GRID[GRID.index("</tbody>"):]
    d = hp.build(empty)
    assert not any(f.name == "ID" for f in d.fields) and any("no data row" in n for n in d.notes)


WIDGETS = (
    '<app-root ng-version="21.0.0"><app-loader></app-loader>'
    '<kendo-dropdownlist formcontrolname="queue" role="combobox" aria-label="Queue"></kendo-dropdownlist>'
    '<mat-select role="combobox" aria-label="County" id="mat-select-4"></mat-select>'
    '<mat-slide-toggle formcontrolname="rush"><button role="switch"></button></mat-slide-toggle>'
    '<input data-testid="ein" type="text" required id="k-1234abcd-1">'
    '<div class="d-none"><input formcontrolname="spouse" type="text"></div>'
    '<div hidden><input formcontrolname="extra" type="text"></div></app-root>')


def test_a_component_dropdown_is_one_dropdown_field_the_step_gives_the_option_text():
    d = hp.build(WIDGETS)
    fields = by_name(d)
    assert fields["QueueDropdown"].cfg == {"locator": "[formcontrolname='queue']", "type": "dropdown"}
    assert fields["CountyDropdown"].cfg == {"locator": "mat-select[aria-label='County']", "type": "dropdown"}
    assert any("QueueDropdown" in n and "option" in n for n in d.notes)


def test_a_switch_is_one_click_found_by_its_role():
    assert by_name(hp.build(WIDGETS))["Rush"].cfg == {"locator": "[formcontrolname='rush'] [role='switch']",
                                                      "type": "click"}


def test_the_sites_own_test_id_is_the_locator_and_the_name():
    ein = by_name(hp.build(WIDGETS))["Ein"]
    assert ein.cfg["locator"] == "input[data-testid='ein']" and ein.required  # the required attribute counts


def test_what_the_page_hides_by_attribute_or_class_stays_out_of_the_step():
    d = hp.build(WIDGETS)
    fields = by_name(d)
    assert fields["Spouse"].hidden and fields["Extra"].hidden
    assert "Spouse" not in d.steps()[0]["formData"] and "Extra" not in d.steps()[0]["formData"]


def test_a_loading_indicator_is_reported():
    assert any("loading indicator" in n for n in hp.build(WIDGETS).notes)
    assert not any("loading indicator" in n for n in hp.build(GRID).notes)


PREVIEW = (
    '<app-root ng-version="21.0.0"><h1 class="page-header">Application Details: Grocery Store: NA-0081-24-311444</h1>'
    '<ul role="tablist"><li role="tab" id="k-tabstrip-tab-1df6b7f5-0"><span>Applicant Information</span></li>'
    '<li role="tab" id="k-tabstrip-tab-1df6b7f5-1"><span>Principal</span></li></ul>'
    '<div class="form-title"><span>Business Information</span></div>'
    '<div class="row"><div class="col-3"><label for="Fingerprints"> City: </label></div>'
    '<div class="col-4"><input readonly class="form-control"></div></div>'
    '<div class="form-title"><span>Mailing Address</span></div>'
    '<div class="row"><div class="col-3"><label> City: </label></div>'
    '<div class="col-4"><input readonly class="form-control"></div></div>'
    '<div class="custom-control custom-checkbox"><input type="checkbox" class="custom-control-input" '
    'id="isHighlyDeficient" name="isHighlyDeficient" disabled>'
    '<label class="custom-control-label" for="isHighlyDeficient">Is Application Highly Deficient</label></div>'
    '<div class="form-title"><span>Fees Information</span></div>'
    '<kendo-grid class="k-grid"><div role="grid"><table><thead><tr role="row" aria-rowindex="1">'
    '<th role="columnheader" aria-colindex="1" aria-label="#"></th>'
    '<th role="columnheader" aria-colindex="2" aria-label="License Name"></th>'
    '<th role="columnheader" aria-colindex="3" aria-label="Comments"></th></tr></thead><tbody>'
    '<tr class="k-master-row" role="row" aria-rowindex="2"><td role="gridcell" aria-colindex="1">1</td>'
    '<td role="gridcell" aria-colindex="2">Temporary retail</td><td role="gridcell" aria-colindex="3">x</td></tr>'
    '<tr class="k-footer-template" role="row" aria-rowindex="3"><td role="gridcell" aria-colindex="2">Total</td>'
    '</tr></tbody></table></div></kendo-grid>'
    '<div class="form-title"><span>Feedback</span></div>'
    '<kendo-grid class="k-grid"><div role="grid"><table><thead><tr role="row" aria-rowindex="1">'
    '<th role="columnheader" aria-colindex="1" aria-label="#"></th>'
    '<th role="columnheader" aria-colindex="2" aria-label="Comments"></th></tr>'
    '<tr class="k-filter-row" role="row" aria-rowindex="2"><td aria-colindex="2" aria-label="Comments Filter">'
    '<input id="k-e5cb10af-6866" type="text" aria-label="Comments Filter"></td></tr></thead><tbody>'
    '<tr class="k-grid-norecords"><td colspan="2">No records available.</td></tr></tbody></table></div>'
    '</kendo-grid>'
    '<input type="button" value="Add Feedback" class="btn" disabled>'
    '<input type="button" value="Back" class="btn"><input type="button" value="Next" class="btn">'
    '<app-loader></app-loader></app-root>')


def test_the_page_name_is_the_screen_not_the_record_shown_on_it():
    assert hp.build(PREVIEW).page_name == "ApplicationDetails"


def test_a_value_with_only_a_label_before_it_is_read_from_that_label_and_named_by_its_section():
    fields = by_name(hp.build(PREVIEW))
    assert fields["City"].cfg == {"locator": "xpath=(//label[normalize-space()='City:'])[1]/following::input[1]",
                                  "type": "text"}
    assert fields["City"].kind == "readonly"
    assert fields["MailingAddressCity"].cfg["locator"] == \
        "xpath=(//label[normalize-space()='City:'])[2]/following::input[1]"


def test_a_bootstrap_checkbox_is_clicked_through_its_label_and_a_disabled_one_is_not_in_the_step():
    d = hp.build(PREVIEW)
    box = by_name(d)["IsApplicationHighlyDeficient"]
    assert box.cfg == {"locator": "label.custom-control-label[for='isHighlyDeficient']", "type": "click"}
    assert box.disabled and box.name not in d.steps()[0]["formData"]


def test_each_tab_is_a_click_named_by_its_text():
    fields = by_name(hp.build(PREVIEW))
    assert fields["PrincipalTab"].cfg == {
        "locator": "[role='tab']:text-is('Principal'), [role='tab']:has(:text-is('Principal'))", "type": "click"}


def test_buttons_are_fields_and_the_step_ends_with_the_forward_one():
    d = hp.build(PREVIEW)
    fields = by_name(d)
    assert fields["Next"].cfg == {"locator": "input[type='button'][value='Next']", "type": "button"}
    assert fields["AddFeedback"].disabled
    assert d.steps() == [{"screen": "ApplicationDetails", "formData": {"Next": "click"}}]


def test_several_grids_each_give_fields_inside_the_grid_they_belong_to_named_by_its_section_title():
    fields = by_name(hp.build(PREVIEW))
    fees = fields["FeesInformationLicenseName"].cfg
    assert fees["locator"] == "[aria-rowindex='2'] [aria-colindex='2']"
    assert fees["within"] == "xpath=//*[normalize-space()='Fees Information']/following::kendo-grid[1]"
    feedback = fields["FeedbackCommentsFilter"].cfg
    assert feedback["locator"] == "[aria-rowindex='2'] [aria-colindex='2'] [aria-label='Comments Filter']"
    assert feedback["within"] == "xpath=//*[normalize-space()='Feedback']/following::kendo-grid[1]"
    assert "FeesInformation" not in fields and "Feedback" not in fields  # "#" is not a column to read


def _grid(columns, rows=()):
    head = "".join(f'<th role="columnheader" aria-colindex="{i}" aria-label="{c}">{c}</th>'
                   for i, c in enumerate(columns, 1))
    body = "".join(f'<tr role="row" aria-rowindex="{n}">'
                   + "".join(f'<td role="gridcell" aria-colindex="{i}">{v}</td>' for i, v in enumerate(r, 1))
                   + "</tr>" for n, r in enumerate(rows, 2))
    return (f'<kendo-grid class="k-grid"><div role="grid"><table><thead><tr role="row" aria-rowindex="1">{head}'
            f'</tr></thead><tbody>{body}</tbody></table></div></kendo-grid>')


def test_a_grid_in_a_component_of_its_own_is_held_by_that_component():
    html = ('<app-root ng-version="21"><app-fee-grid>' + _grid(["Fee"], [["10"]]) + '</app-fee-grid>'
            '<app-document-grid>' + _grid(["File"], [["a.pdf"]]) + '</app-document-grid></app-root>')
    fields = by_name(hp.build(html))
    assert fields["FeeGridFee"].cfg["within"] == "app-fee-grid .k-grid"
    assert fields["DocumentGridFile"].cfg["within"] == "app-document-grid .k-grid"


def test_grids_with_no_title_are_held_by_a_column_only_they_have_else_by_position():
    html = ('<app-root ng-version="21">' + _grid(["Name", "Fee"], [["x", "1"]]) + _grid(["Name"], [["y"]])
            + '</app-root>')
    within = sorted({f.cfg["within"] for f in hp.build(html).fields})
    assert within == [".k-grid:has([role='columnheader'][aria-label='Fee'])", ":nth-match(.k-grid, 2)"]


def test_a_grid_with_no_records_gives_its_filters_and_says_so_and_a_footer_is_not_a_data_row():
    d = hp.build(PREVIEW)
    assert any("Feedback" in n and "no records" in n for n in d.notes)
    assert "FeesInformationLicenseName" in by_name(d)
    assert "(row 2)" in next(n for n in d.notes if "FeesInformation" in n)


def test_a_field_name_starts_with_a_letter():
    html = ('<app-root ng-version="21"><kendo-grid class="k-grid"><div role="grid"><table><tr role="row" '
            'aria-rowindex="2" class="k-filter-row"><td aria-colindex="8" aria-label="500\' Filter">'
            '<input aria-label="500\' Filter"></td></tr></table></div></kendo-grid></app-root>')
    assert [f.name for f in hp.build(html).fields] == ["Field500Filter"]


DASHBOARD = (
    '<app-root ng-version="21.0.0"><app-header><nav class="navbar"><a class="nav-link" id="menu46">LICENSING</a>'
    '<a class="dropdown-item">Examiner Workload</a></nav></app-header>'
    '<h1>My Dashboard / Examiner\'s Supervisor</h1>'
    '<div class="list-group"><a class="list-group-item">New Application</a></div>'
    '<kendo-grid class="k-grid"><div role="grid"><table><thead><tr role="row" aria-rowindex="1">'
    '<th role="columnheader" aria-colindex="1" aria-label="Select"></th>'
    '<th role="columnheader" aria-colindex="2" aria-label="ID"></th>'
    '<th role="columnheader" aria-colindex="3" aria-label="Actions"></th></tr>'
    '<tr class="k-filter-row" role="row" aria-rowindex="2">'
    '<td aria-colindex="1" aria-label="Select Filter"><input type="checkbox" id="mat-mdc-checkbox-0-input">'
    '<label class="mdc-label" for="mat-mdc-checkbox-0-input"></label></td>'
    '<td aria-colindex="2" aria-label="ID Filter"><input aria-label="ID Filter">'
    '<kendo-dropdownlist role="combobox" aria-label="Filter cell operators for ID"></kendo-dropdownlist></td></tr>'
    '</thead><tbody>'
    '<tr class="k-master-row" role="row" aria-rowindex="3"><td role="gridcell" aria-colindex="1"></td>'
    '<td role="gridcell" aria-colindex="2"><a class="lnk">NA-1</a><span title="offPremises" class="fas"></span></td>'
    '<td role="gridcell" aria-colindex="3"><span title="Edit" class="grid-action-icons"></span></td></tr>'
    '<tr class="k-master-row" role="row" aria-rowindex="4"><td role="gridcell" aria-colindex="1"></td>'
    '<td role="gridcell" aria-colindex="2"><a class="lnk">NA-2</a><span title="Hearing Completed"></span></td>'
    '<td role="gridcell" aria-colindex="3"><span title="Edit" class="grid-action-icons"></span>'
    '<span title="Claim" class="grid-action-icons"></span></td></tr>'
    '</tbody></table></div><kendo-pager><button title="Go to the next page" class="k-pager-nav"></button>'
    '<button title="Page 2">2</button><kendo-dropdownlist role="combobox" aria-label="items per page">'
    '</kendo-dropdownlist></kendo-pager></kendo-grid>'
    '<div class="form-title"><span>Business</span></div><i title="Edit" class="fas"></i>'
    '<div class="form-title"><span>Landlord</span></div><i title="Edit" class="fas"></i>'
    '<div role="dialog"><button>Yes</button></div>'
    '<input type="date" name="eventDate"><kendo-maskedtextbox><input name="phone"></kendo-maskedtextbox>'
    '<app-unsaved-pop-up-page></app-unsaved-pop-up-page></app-root>')


def test_what_is_done_to_a_row_is_found_by_the_rows_text_from_every_row():
    fields = by_name(hp.build(DASHBOARD))
    assert fields["Edit"].cfg == {"locator": ".k-grid tr:has(:text-is('{value}')) [title='Edit']", "type": "button",
                                  "index": "0"}
    assert fields["Claim"].cfg["locator"] == ".k-grid tr:has(:text-is('{value}')) [title='Claim']"  # only on row 2
    assert fields["HearingCompletedIcon"].kind == "row"
    assert fields["IDLink"].cfg == {"locator": ".k-grid tr:has(:text-is('{value}')) [aria-colindex='2'] a",
                                    "type": "link", "index": "0"}


def test_the_filter_row_gives_select_all_and_each_filters_operator():
    fields = by_name(hp.build(DASHBOARD))
    assert fields["SelectAll"].cfg == {
        "locator": ".k-grid [aria-rowindex='2'] [aria-colindex='1'] label.mdc-label", "type": "click"}
    assert fields["IDFilterOperator"].cfg == {
        "locator": ".k-grid [aria-rowindex='2'] [aria-colindex='2'] kendo-dropdownlist[role='combobox']",
        "type": "dropdown"}


def test_the_pager_is_read_with_its_grid():
    fields = by_name(hp.build(DASHBOARD))
    assert fields["NextPage"].cfg == {"locator": ".k-grid [title='Go to the next page']", "type": "button"}
    assert fields["GoToPage"].cfg["locator"] == ".k-grid [title='Page {value}']"
    assert fields["ItemsPerPage"].cfg == {"locator": ".k-grid [aria-label='items per page']", "type": "dropdown"}


def test_links_and_titled_icons_are_fields_named_by_their_section_when_repeated():
    fields = by_name(hp.build(DASHBOARD))
    assert fields["NewApplication"].cfg["type"] == "link"
    assert fields["BusinessEditIcon"].cfg == {"locator": "i[title='Edit']", "type": "button", "index": "0"}
    assert fields["LandlordEditIcon"].cfg["index"] == "1"


def test_the_navigation_menu_is_left_out_and_said_so():
    d = hp.build(DASHBOARD)
    assert "LICENSING" not in by_name(d) and "ExaminerWorkload" not in by_name(d)
    assert any("navigation menu (2 links" in n for n in d.notes)


def test_a_dialogs_buttons_are_held_by_the_dialog_and_an_empty_dialog_is_reported():
    d = hp.build(DASHBOARD)
    assert by_name(d)["DialogYes"].cfg["locator"].startswith("[role='dialog'] button:text-is('Yes')")
    assert any("app-unsaved-pop-up-page" in n for n in d.notes)


def test_the_page_title_is_checked_by_the_run():
    assert hp.build(DASHBOARD).page_json()["titleContains"] == "My Dashboard / Examiner's Supervisor"
    assert hp.build(PREVIEW).title == {"titleLocator": "h1.page-header", "titleContains": "Application Details"}


def test_a_native_date_takes_an_iso_date_and_a_masked_box_is_typed():
    fields = by_name(hp.build(DASHBOARD))
    assert fields["EventDate"].cfg == {"locator": "input[name='eventDate']", "type": "text",
                                       "autoGen": "getDateBetween(-30, 0, '%Y-%m-%d')"}
    assert fields["Phone"].cfg["typeKeys"] is True


KENDO_FORM = (
    '<app-root ng-version="21.0.0">'
    '<kendo-combobox formcontrolname="county"><input class="k-input-inner" role="combobox" id="k-11aa22bb-1">'
    '</kendo-combobox>'
    '<kendo-autocomplete formcontrolname="city"><input aria-autocomplete="list"></kendo-autocomplete>'
    '<kendo-multiselect formcontrolname="counties"><input class="k-input-inner" role="combobox"></kendo-multiselect>'
    '<mat-select formcontrolname="roles" role="combobox" aria-multiselectable="true"></mat-select>'
    '<select name="languages" multiple><option value="en">English</option></select>'
    '<kendo-datepicker formcontrolname="eventDate"><kendo-dateinput><input role="combobox"></kendo-dateinput>'
    '</kendo-datepicker>'
    '<kendo-timepicker formcontrolname="startTime"><kendo-dateinput><input role="combobox"></kendo-dateinput>'
    '</kendo-timepicker>'
    '<kendo-datetimepicker formcontrolname="hearingAt"><kendo-dateinput><input role="combobox"></kendo-dateinput>'
    '</kendo-datetimepicker>'
    '<div class="form-title"><span>Documents</span></div>'
    '<kendo-upload><div class="k-upload"><input type="file" id="k-33cc44dd-1" tabindex="-1" aria-hidden="true">'
    '</div></kendo-upload>'
    '<kendo-upload><div class="k-upload"><input type="file" id="k-33cc44dd-2" tabindex="-1" aria-hidden="true">'
    '</div></kendo-upload>'
    '<input type="file" formcontrolname="file"></app-root>')


def test_a_box_you_type_in_to_pick_from_a_list_is_a_dropdown_not_a_text_box():
    fields = by_name(hp.build(KENDO_FORM))
    assert fields["CountyDropdown"].cfg == {"locator": "[formcontrolname='county'] [role='combobox']",
                                            "type": "dropdown"}
    assert fields["CityDropdown"].cfg == {"locator": "[formcontrolname='city'] input", "type": "dropdown"}
    assert "County" not in fields and "City" not in fields  # not read a second time as text


def test_a_multiselect_is_a_dropdown_that_takes_several_options():
    d = hp.build(KENDO_FORM)
    fields = by_name(d)
    assert fields["CountiesDropdown"].cfg["type"] == "dropdown" and "several" in fields["CountiesDropdown"].label
    assert "several" in fields["RolesDropdown"].label
    assert any("CountiesDropdown" in n and "A|B" in n for n in d.notes)
    assert "several" in fields["Languages"].label and fields["Languages"].cfg["type"] == "select"


def test_dates_times_and_date_times_are_typed_with_a_value_of_their_kind():
    fields = by_name(hp.build(KENDO_FORM))
    assert fields["EventDate"].cfg == {"locator": "[formcontrolname='eventDate'] input", "type": "text",
                                       "typeKeys": True, "autoGen": "getDateBetween(-30, 0, '%m/%d/%Y')"}
    assert fields["StartTime"].cfg["autoGen"] == "getDateBetween(0, 0, '%I:%M %p')"
    assert fields["HearingAt"].cfg["autoGen"] == "getDateBetween(-30, 0, '%m/%d/%Y %I:%M %p')"


def test_a_kendo_uploads_hidden_input_is_held_by_its_component_and_position():
    fields = by_name(hp.build(KENDO_FORM))
    assert fields["DocumentsUpload"].cfg == {"locator": "kendo-upload input[type='file']", "type": "document",
                                             "autoGen": "document", "index": "0"}
    assert fields["DocumentsUpload2"].cfg["index"] == "1"
    assert fields["File"].cfg == {"locator": "[formcontrolname='file']", "type": "document", "autoGen": "document"}


def test_radios_outside_any_container_are_one_question_clicked_through_their_own_labels():
    d = hp.build("""<label class="required">Do you have an interest?</label>
        <div><input type="radio" id="Q3_yes" name="Q3" value="Yes"><label for="Q3_yes">Yes</label></div>
        <div><input type="radio" id="Q3_no" name="Q3" value="No"><label for="Q3_no">No</label></div>
        <div><input type="radio" name="Size" value="S"><input type="radio" name="Size" value="L"></div>
        <button type="submit">Save &amp; Continue</button>""")
    fields = by_name(d)
    assert fields["DoYouHaveAnInterest_Yes"].cfg == {"locator": "label[for='Q3_yes']", "type": "click"}
    assert fields["DoYouHaveAnInterest_No"].cfg == {"locator": "label[for='Q3_no']", "type": "click"}
    assert fields["DoYouHaveAnInterest_No"].kind == "choice" and fields["DoYouHaveAnInterest_No"].group == \
        fields["DoYouHaveAnInterest_Yes"].group
    sizes = [f.cfg["locator"] for f in d.fields if "Size" in f.cfg["locator"]]
    assert sizes == ["input[type='radio'][name='Size'][value='S']", "input[type='radio'][name='Size'][value='L']"]
    assert d.form_data()["DoYouHaveAnInterest_No"] == "click" and "DoYouHaveAnInterest_Yes" not in d.form_data()
