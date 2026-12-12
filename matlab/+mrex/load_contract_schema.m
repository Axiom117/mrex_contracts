function schema = load_contract_schema(name)
%LOAD_CONTRACT_SCHEMA  Load an authoritative L0 JSON Schema.
%
%   SCHEMA = mrex.load_contract_schema('manifest.schema.json') reads and
%   jsondecodes schemas/manifest.schema.json from the contract root resolved
%   by mrex.contracts_dir(). The returned struct is the raw schema, so it is
%   byte-for-byte the definition Python validates against - never a copy.
%
%   Schemas are JSON. SPI documents under spi/ are YAML, which MATLAB cannot
%   parse natively; locate them with mrex.contract_asset('spi', ...) and let
%   the plugin choose its reader.
%
%   Errors: mrex:contracts:assetNotFound when the schema is missing;
%   mrex:contracts:invalidSchema when it does not decode to a JSON object.
%
%   See also mrex.contracts_dir, mrex.contract_asset.

if nargin < 1
    error('mrex:contracts:invalidSchema', ...
        'load_contract_schema() needs a schema file name.');
end

path = mrex.contract_asset('schemas', name);
try
    schema = jsondecode(fileread(path));
catch exc
    error('mrex:contracts:invalidSchema', ...
        'Cannot parse %s as JSON: %s', path, exc.message);
end

if ~isstruct(schema)
    error('mrex:contracts:invalidSchema', ...
        '%s must decode to a JSON object.', path);
end
end
