// Saudi-Job-Insights: Power Query (M) for loading the CSV exports.
// 1) Create a text parameter  DataFolder  = full path to data/processed/powerbi/ (ending with a backslash)
//    or the raw GitHub URL of that folder (https://raw.githubusercontent.com/<user>/Saudi-Job-Insights/main/data/processed/powerbi/).
// 2) Create one blank query per table and paste the matching block (each block is a separate query).

// ---- helper function: fnLoadCsv (query name: fnLoadCsv)
(fileName as text) as table =>
let
    Source = if Text.StartsWith(DataFolder, "http") then Web.Contents(DataFolder & fileName) else File.Contents(DataFolder & fileName),
    Csv = Csv.Document(Source, [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Csv, [PromoteAllScalars = true])
in
    Promoted

// ---- dim_period
let
    Source = fnLoadCsv("dim_period.csv"),
    Typed = Table.TransformColumnTypes(Source, {{"period", type text}, {"year", Int64.Type}, {"quarter", Int64.Type},
                                                 {"period_index", Int64.Type}, {"period_start", type date}}),
    Label = Table.AddColumn(Typed, "quarter_label", each Text.From([year]) & " Q" & Text.From([quarter]), type text)
in
    Label

// ---- dim_region  (same pattern for dim_occupation, dim_activity, dim_skill)
let
    Source = fnLoadCsv("dim_region.csv"),
    Typed = Table.TransformColumnTypes(Source, {{"region_code", type text}, {"name_en", type text}, {"name_ar", type text}})
in
    Typed

// ---- fact_insured_region  (same pattern for fact_insured_occupation / _activity, fact_new_region / _occupation)
let
    Source = fnLoadCsv("fact_insured_region.csv"),
    Typed = Table.TransformColumnTypes(Source, {{"period", type text}, {"region_code", type text}, {"nationality", type text},
                                                 {"sex", type text}, {"value", type number}}),
    NoBlank = Table.SelectRows(Typed, each [value] <> null)
in
    NoBlank

// ---- fact_unemployment_series (rates are in %, e.g. 6.48)
let
    Source = fnLoadCsv("fact_unemployment_series.csv"),
    Typed = Table.TransformColumnTypes(Source, {{"period", type text}, {"nationality", type text}, {"sex", type text}, {"value", type number}})
in
    Typed

// ---- fact_lfs_region
let
    Source = fnLoadCsv("fact_lfs_region.csv"),
    Typed = Table.TransformColumnTypes(Source, {{"period", type text}, {"region_code", type text}, {"measure", type text},
                                                 {"nationality", type text}, {"sex", type text}, {"value", type number}})
in
    Typed

// ---- fact_wage
let
    Source = fnLoadCsv("fact_wage.csv"),
    Typed = Table.TransformColumnTypes(Source, {{"period", type text}, {"breakdown", type text}, {"member", type text},
                                                 {"nationality", type text}, {"sex", type text}, {"value", Currency.Type}})
in
    Typed

// ---- fact_posting
let
    Source = fnLoadCsv("fact_posting.csv"),
    Typed = Table.TransformColumnTypes(Source, {{"posting_id", Int64.Type}, {"experience_min", type number}, {"date_posted", type date}}),
    Bools = Table.TransformColumns(Typed, {{"nationals_only", each _ = "True" or _ = "1", type logical},
                                           {"is_data_ai_bi", each _ = "True" or _ = "1", type logical},
                                           {"has_skills_field", each _ = "True" or _ = "1", type logical},
                                           {"has_salary", each _ = "True" or _ = "1", type logical}})
in
    Bools

// ---- bridge_posting_skill
let
    Source = fnLoadCsv("bridge_posting_skill.csv"),
    Typed = Table.TransformColumnTypes(Source, {{"posting_id", Int64.Type}, {"skill", type text}})
in
    Typed
