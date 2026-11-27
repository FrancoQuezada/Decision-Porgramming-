const Exact = Rational{BigInt}
exact(x::Real) = isfinite(x) ? convert(Exact, x) : throw(ArgumentError("nonfinite input"))

function probability_vector(v)
    q = exact.(v)
    all(>=(0), q) || throw(ArgumentError("negative probability"))
    abs(Float64(sum(q)) - 1) <= 1e-12 || throw(ArgumentError("probabilities must sum to one"))
    q ./ sum(q) # exact normalization of the supplied numerical distribution
end

export Exact
