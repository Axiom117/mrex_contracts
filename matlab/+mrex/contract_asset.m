function path = contract_asset(varargin)
%CONTRACT_ASSET  Resolve a file below the authoritative contract root.
%
%   PATH = mrex.contract_asset('spi', 'IManipulatorDriver.yaml')
%   PATH = mrex.contract_asset('schemas', 'manifest.schema.json')
%
%   The file must exist. MATLAB only resolves it: the caller chooses how to
%   read it (JSON through jsondecode, YAML through the plugin's own reader).
%   Nothing is copied into this repository, so every language reads the same
%   SSOT that Python validates against.
%
%   Errors: mrex:contracts:assetNotFound for an empty, absolute or escaping
%   component, or when the file is missing.
%
%   See also mrex.contracts_dir, mrex.load_contract_schema.

if nargin < 1
    error('mrex:contracts:assetNotFound', ...
        'contract_asset() needs at least one path component.');
end

parts = cell(1, nargin);
for k = 1:nargin
    parts{k} = char(varargin{k});
    if isempty(parts{k}) || strcmp(parts{k}, '..') || ...
            contains(parts{k}, '/') || contains(parts{k}, '\')
        error('mrex:contracts:assetNotFound', ...
            'Contract asset components must be plain names, got "%s".', parts{k});
    end
end

path = fullfile(mrex.contracts_dir(), parts{:});
if ~isfile(path)
    error('mrex:contracts:assetNotFound', 'Contract asset not found: %s', path);
end
end
