function [root, version] = contracts_dir()
%CONTRACTS_DIR  Locate the authoritative L0 contract assets.
%
%   ROOT = mrex.contracts_dir() returns the contract root that supplies
%   VERSION, schemas/ and spi/. The microkernel injects MREX_CONTRACTS_DIR;
%   when it is unset (a checkout running its own tests), the checkout that
%   contains this file is used, mirroring the Python fallback to _assets.
%
%   [ROOT, VERSION] = mrex.contracts_dir() also returns the SemVer string.
%   MATLAB has no installed package snapshot to compare against, so the
%   caller (the kernel bridge or a plugin) arbitrates VERSION against its
%   own contract_version.
%
%   Errors: mrex:contracts:badContractsDir when MREX_CONTRACTS_DIR is set
%   but does not look like an L0 root; mrex:contracts:assetsNotFound when
%   this file does not live in a checkout.
%
%   See also mrex.contract_asset, mrex.load_contract_schema.

markers = {'VERSION', 'schemas', 'spi'};
injected = getenv('MREX_CONTRACTS_DIR');

if ~isempty(injected)
    candidate = injected;
    error_id = 'mrex:contracts:badContractsDir';
else
    here = fileparts(mfilename('fullpath'));      % contracts/matlab/+mrex
    candidate = fileparts(fileparts(here));       % contracts
    error_id = 'mrex:contracts:assetsNotFound';
end

missing = {};
for k = 1:numel(markers)
    marker = fullfile(candidate, markers{k});
    if ~exist(marker, 'file') && ~exist(marker, 'dir')
        missing{end + 1} = markers{k}; %#ok<AGROW>
    end
end

if ~isempty(missing)
    if isempty(injected)
        error(error_id, ...
            ['Cannot find the L0 contract assets: %s is not a contract root ' ...
             '(missing %s). Set MREX_CONTRACTS_DIR to a contracts checkout.'], ...
            candidate, strjoin(missing, ', '));
    end
    error(error_id, ...
        ['MREX_CONTRACTS_DIR is set to %s, but that directory does not look ' ...
         'like an L0 contract root (missing %s).'], ...
        candidate, strjoin(missing, ', '));
end

root = char(candidate);
version = strtrim(fileread(fullfile(root, 'VERSION')));
end
