function diagram_payload(id::InfluenceDiagramInstance)
    nodes=Dict{String,Any}[]
    for node in id.nodes
        row=Dict{String,Any}("name"=>string(node.name),"states"=>node.states)
        if node isa ChanceNode
            merge!(row,Dict("kind"=>"chance","parents"=>node.parents,
                "dimensions"=>collect(size(node.kernel)),"values"=>string.(vec(node.kernel))))
        else
            merge!(row,Dict("kind"=>"decision","information"=>node.information))
        end
        push!(nodes,row)
    end
    utilities=[Dict("scope"=>u.scope,"dimensions"=>collect(size(u.values)),
        "values"=>string.(vec(u.values))) for u in id.utilities]
    Dict("format"=>"finite-id-exact-v1","nodes"=>nodes,"utilities"=>utilities)
end
function diagram_hash(id::InfluenceDiagramInstance)
    io=IOBuffer();TOML.print(io,diagram_payload(id);sorted=true)
    bytes2hex(sha256(take!(io)))
end
function save_diagram(path,id::InfluenceDiagramInstance;metadata=Dict{String,Any}())
    payload=diagram_payload(id);payload["metadata"]=metadata
    mkpath(dirname(path));open(io->TOML.print(io,payload;sorted=true),path,"w")
    path
end
function load_diagram(path)
    d=TOML.parsefile(path)
    d["format"]=="finite-id-exact-v1" || throw(ArgumentError("diagram format"))
    function values(row)
        parseq(s)=let parts=split(s,"//");parse(BigInt,parts[1])//parse(BigInt,parts[2]);end
        Array(reshape(parseq.(row["values"]),Tuple(Int.(row["dimensions"]))))
    end
    nodes=AbstractIDNode[]
    for row in d["nodes"]
        if row["kind"]=="chance"
            push!(nodes,ChanceNode(Symbol(row["name"]),Int(row["states"]),Int.(row["parents"]),values(row)))
        elseif row["kind"]=="decision"
            push!(nodes,DecisionNode(Symbol(row["name"]),Int(row["states"]),Int.(row["information"])))
        else
            throw(ArgumentError("node kind"))
        end
    end
    InfluenceDiagramInstance(nodes,[UtilityFactor(Int.(row["scope"]),values(row)) for row in d["utilities"]])
end
export diagram_hash, save_diagram, load_diagram
