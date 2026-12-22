% Run allotax program from bash command
% 
% UPDATES:
% - 12/22/2026 (AO): created public release version

function allotax_runner(experiments_to_run_str, ngram_list_str, text_processing_conditions_str, replacement_rank_min_str, group1s_str,group2s_str)
%% Wrapper function to parse inputs from bashh and call main_allotax
% Inputs are strings:
%   experiments_to_run_str: 'candor,fremic,santa_barbara_corpus,switchboard_corpus'
%   ngram_list_str: '1,2'
%   text_processing_conditions_str: 'false,false;true,false'
%   replacement_rank_min_str: '0.01'
%	group1s_str: 'storycorps_reference'

%% Parse inputs
if nargin < 4
    error('Not enough input arguments.');
end

% Parse experiments
experiments_to_run = strtrim(strsplit(experiments_to_run_str, ','));

% Parse ngrams
ngram_list = str2num(ngram_list_str); %#ok<ST2NM>

% Parse text processing conditions
cond_cells = strsplit(text_processing_conditions_str, ';');
text_processing_conditions = cell(length(cond_cells),1);
for i = 1:length(cond_cells)
    tf_str = strtrim(strsplit(cond_cells{i}, ','));
    % convert to logical array
    text_processing_conditions{i} = cellfun(@(x) strcmpi(x,'true'), tf_str);
end

% Parse replacement rank min
replacement_rank_min = str2double(replacement_rank_min_str);

% Parse groups
group1s = strtrim(strsplit(group1s_str, ','));
group2s = strtrim(strsplit(group2s_str, ','));

%% Call main_allotax
main_allotax(replacement_rank_min, ngram_list, text_processing_conditions, experiments_to_run, group1s, group2s);

end
