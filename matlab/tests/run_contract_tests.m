function run_contract_tests(repo_root)
%RUN_CONTRACT_TESTS  Contract-asset resolution and schema loading.
%
%   matlab -batch "addpath('matlab'); addpath('matlab/tests'); run_contract_tests(pwd)"
%
%   Verifies:
%     1. mrex.contracts_dir() falls back to this checkout when the kernel has
%        not injected MREX_CONTRACTS_DIR, and reports the matching VERSION;
%     2. every schema loads through mrex.load_contract_schema() and decodes
%        to the same document as a direct read of schemas/;
%     3. every SPI document resolves through mrex.contract_asset();
%     4. an injected root is honoured, and a bad one fails fast.

if nargin < 1
    repo_root = pwd;
end
repo_root = char(repo_root);
% mrex.contracts_dir() compares against the absolute checkout path.
saved_pwd = pwd;
cleanup_pwd = onCleanup(@() cd(saved_pwd));
cd(repo_root);
repo_root = pwd;

fprintf('== contract root resolution ==\n');
test_checkout_fallback(repo_root);
test_injected_root(repo_root);
test_bad_injected_root();

fprintf('== schema and SPI assets ==\n');
test_schemas(repo_root);
test_frame_schemas(repo_root);
test_spi_assets();
test_missing_asset();

fprintf('ALL MATLAB CONTRACT TESTS PASSED\n');
end

% --------------------------------------------------------------- resolution

function test_checkout_fallback(repo_root)
saved = getenv('MREX_CONTRACTS_DIR');
setenv('MREX_CONTRACTS_DIR', '');
cleanup = onCleanup(@() setenv('MREX_CONTRACTS_DIR', saved));

[root, version] = mrex.contracts_dir();
assert(strcmp(root, repo_root), ...
    'contracts_dir() must resolve the checkout, got %s', root);
expected = strtrim(fileread(fullfile(repo_root, 'VERSION')));
assert(strcmp(version, expected), ...
    'contracts_dir() must report VERSION %s, got %s', expected, version);
end

function test_injected_root(repo_root)
saved = getenv('MREX_CONTRACTS_DIR');
setenv('MREX_CONTRACTS_DIR', repo_root);
cleanup = onCleanup(@() setenv('MREX_CONTRACTS_DIR', saved));

root = mrex.contracts_dir();
assert(strcmp(root, repo_root), ...
    'MREX_CONTRACTS_DIR must win, got %s', root);
end

function test_bad_injected_root()
saved = getenv('MREX_CONTRACTS_DIR');
setenv('MREX_CONTRACTS_DIR', tempname);
cleanup = onCleanup(@() setenv('MREX_CONTRACTS_DIR', saved));

threw = false;
try
    mrex.contracts_dir(); %#ok<NASGU>
catch exc
    threw = true;
    assert(strcmp(exc.identifier, 'mrex:contracts:badContractsDir'), ...
        'bad MREX_CONTRACTS_DIR must raise mrex:contracts:badContractsDir, got %s', ...
        exc.identifier);
end
assert(threw, 'bad MREX_CONTRACTS_DIR must fail fast');
end

% ------------------------------------------------------------------- assets

function test_schemas(repo_root)
files = dir(fullfile(repo_root, 'schemas', '*.schema.json'));
assert(~isempty(files), 'schemas/ must contain contract schemas');
for k = 1:numel(files)
    name = files(k).name;
    schema = mrex.load_contract_schema(name);
    assert(isstruct(schema) && isfield(schema, 'title'), ...
        '%s must decode to a schema object with a title', name);

    direct = jsondecode(fileread(fullfile(repo_root, 'schemas', name)));
    assert(isequal(schema, direct), ...
        '%s must match the authoritative file under schemas/', name);
end
end

function test_frame_schemas(repo_root)
names = {'Pose6D', 'ToolState', 'ManipulatorState', 'TrajectoryPoint', ...
         'TargetState', 'TargetBatch'};
matlab_types = containers.Map( ...
    {'uint64', 'uint32', 'uint16', 'uint8', 'float64', 'float32', 'bool'}, ...
    {'uint64', 'uint32', 'uint16', 'uint8', 'double', 'single', 'logical'});
for k = 1:numel(names)
    class_name = names{k};
    snake_case = regexprep(class_name, '6D$', '6d');
    snake_case = regexprep(snake_case, '(?<=[a-z0-9])([A-Z])', '_$1');
    filename = fullfile(repo_root, 'schemas', [lower(snake_case) '.schema.json']);
    schema = jsondecode(fileread(filename));
    fields = fieldnames(schema.properties);
    metadata = meta.class.fromName(['mrex.contracts.' class_name]);
    all_properties = metadata.PropertyList;
    data_properties = all_properties(~[all_properties.Constant]);
    property_names = string({data_properties.Name});
    assert(isequal(sort(string(fields(:))), sort(property_names(:))), ...
        '%s data properties must match its schema', class_name);

    for j = 1:numel(fields)
        name = fields{j};
        spec = schema.properties.(name);
        prop = data_properties(find(strcmp(property_names, name), 1));
        if isfield(spec, 'readOnly') && spec.readOnly
            assert(prop.Dependent, ...
                'TargetBatch.valid_count must be a dependent property derived from items');
            continue
        end
        if strcmp(name, 'items') && strcmp(class_name, 'TargetBatch')
            assert(strcmp(spec.type, 'array') && ...
                strcmp(spec.items.x_ref, 'urn:mrex:contracts:target_state:0.1.0'), ...
                'TargetBatch.items must reference the TargetState schema');
            batch = mrex.contracts.TargetBatch();
            assert(isa(batch.items, 'mrex.contracts.TargetState'), ...
                'TargetBatch.items must contain TargetState objects');
            continue
        end
        assert(~isempty(prop.Validation), ...
            '%s.%s must declare its MATLAB primitive type', class_name, name);
        assert(isfield(spec, 'x_mrex_type') || isfield(spec, 'items'), ...
            '%s.%s is missing a primitive annotation: %s', class_name, name, jsonencode(spec));
        if isfield(spec, 'x_mrex_type')
            primitive = spec;
            expected_length = 1;
        else
            primitive = spec.items;
            expected_length = spec.maxItems;
        end
        assert(strcmp(prop.Validation.Class.Name, matlab_types(primitive.x_mrex_type)), ...
            '%s.%s has the wrong MATLAB type', class_name, name);
        actual_size = zeros(1, numel(prop.Validation.Size));
        for dimension = 1:numel(prop.Validation.Size)
            actual_size(dimension) = prop.Validation.Size(dimension).Length;
        end
        assert(isequal(actual_size, [1 expected_length]), ...
            '%s.%s has the wrong MATLAB array length', class_name, name);
    end
end
end

function test_spi_assets()
names = {'IPlugin.yaml', 'IManipulatorDriver.yaml', ...
         'IEndEffectorDriver.yaml', 'IKinematicModel.yaml'};
for k = 1:numel(names)
    path = mrex.contract_asset('spi', names{k});
    assert(isfile(path), 'SPI asset %s must exist, resolved to %s', names{k}, path);
end
end

function test_missing_asset()
threw = false;
try
    mrex.load_contract_schema('does_not_exist.schema.json'); %#ok<NASGU>
catch exc
    threw = true;
    assert(strcmp(exc.identifier, 'mrex:contracts:assetNotFound'), ...
        'a missing schema must raise mrex:contracts:assetNotFound, got %s', ...
        exc.identifier);
end
assert(threw, 'a missing schema must fail');
end
