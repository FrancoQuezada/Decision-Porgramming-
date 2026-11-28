include("generate.jl")

function validate_campaign(destination)
    manifest = TOML.parsefile(joinpath(destination, "manifest.toml"))
    manifest["schema"] == "sequential-informative-oil-v1" || error("unknown manifest schema")
    sizes=manifest["sizes"]
    sizes in (collect(1:5),collect(6:8)) || error("unexpected size cohort")
    manifest["master_seed"]==MASTER_SEED || error("master seed mismatch")
    if sizes==collect(6:8)
        parent=joinpath(ROOT,"problems","sequential_oil_wildcatter","instances","informative","manifest.toml")
        manifest["parent_manifest_sha256"]==sha256_file(parent) || error("parent manifest changed")
    end
    records = manifest["records"]
    expected=5*length(sizes)
    length(records) == expected || error("wrong instance count")
    length(unique([r["id"] for r in records])) == expected || error("duplicate instance ids")
    length(unique([r["seed"] for r in records])) == expected || error("duplicate seeds")
    length(unique([r["instance_sha256"] for r in records])) == expected || error("duplicate physical instances")
    for m in sizes
        group = filter(r -> r["M"] == m, records)
        length(group) == 5 || error("expected five instances at M=$(m)")
        sort!(group;by=r->r["seed_id"])
        [r["seed_id"] for r in group]==collect(1:5) || error("invalid seed indices at M=$(m)")
        candidate=0
        for r in group
            while true
                candidate+=1
                candidate<=r["candidate_index"] || error("candidate acceptance mismatch")
                seed=MASTER_SEED+100_000*m+candidate
                a,b=informative_values(generate_oil(m,seed;kind=:informative))
                b>a || continue
                candidate==r["candidate_index"] && seed==r["seed"] ||
                    error("accepted instance is not next in seed order")
                break
            end
        end
    end
    for record in records
        path = joinpath(destination, record["instance_file"])
        isfile(path) || error("missing instance: $(record["id"])")
        sha256_file(path) == record["file_sha256"] || error("file checksum mismatch: $(record["id"])")
        x = load_oil(path)
        instance_hash(x) == record["instance_sha256"] || error("instance hash mismatch: $(record["id"])")
        ntests(x) == record["M"] || error("test count mismatch: $(record["id"])")
        replay = generate_oil(record["M"], record["seed"]; kind=:informative)
        instance_hash(replay) == record["instance_sha256"] || error("generator replay mismatch: $(record["id"])")
        empty_value, full_value = informative_values(x)
        full_value > empty_value || error("F(N) <= F(empty): $(record["id"])")
        string(empty_value) == record["F_empty_exact"] || error("F(empty) mismatch: $(record["id"])")
        string(full_value) == record["F_full_exact"] || error("F(N) mismatch: $(record["id"])")
    end
    println("Validated ",expected," reproducible informative instances")
end

if abspath(PROGRAM_FILE) == @__FILE__
    length(ARGS) == 1 || error("validate_instances.jl CAMPAIGN_DIRECTORY")
    validate_campaign(abspath(only(ARGS)))
end
