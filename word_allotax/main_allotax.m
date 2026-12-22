% Create allotaxonograph figures for different comparisons
% 
% Allotaxonometry resources:
%	Dodds et al., 2023 https://arxiv.org/abs/2002.09770
%	MATLAB package documentation: https://gitlab.com/compstorylab/allotaxonometer

% Notes on setup with MATLAB package
%{
The allotaxonometer README suggests that
 you create a startup.m file in your MATLAB directory 
 (e.g., Users/Documents/MATLAB/startup.m). The README details what should 
 be included in this file. When you start MATLAB, the startup.m script will
 automatically make sure the approrpriate allotaxonometry paths are
 added/removed, so MATLAB knows where to find the right files for
 generating allotaxonographs. As an alternative, I've added a function
 (allotax_setup) that will add/remove the paths. Therefore, you do not
 need to create a startup.m file. If you prefer to use the startup.m file,
 just remove the function call.
%}
% To run this script, use updated components of MATLAB allotaxonometry package
% - figallotaxonometer9000_basic_mods.m (modified and renamed)
% - loadcolors.m (modified)
% - print_universal.m (modified)
%
% UPDATES:
% - 12/22/2026 (AO): created public release version
function main_allotax(replacement_rank_min, ngram_list, text_processing_conditions, experiments_to_run, group1s,group2s)
	% Wrapper function to create allotaxonograph figures for different comparisons
	%
	% Inputs
    % replacement_rank_min defines replacement threshold 
    % any words with ranks less than this (less than percent of all ranks or less than rank integer) are replaced with placeholder from dictionary
    % - replacement_rank_min is given as percent (proportion) of all ranks or as
    % an integer (rank) of maximum rank for either corpus
    % - all elements below the specified rank are replaced
    %       - lower values are higher rank (1 is the highest rank)
    %       - lower values indicate greater contribution
    % - examples, assuming there are ~100 ranks:
    %       - if replacement_rank_min = 1.0, then elements with ranks from 1 to
    %       100 are replaced
    %       - if replacement_rank_min = 0.25, then elements with ranks from 26
    %       to 100 are replaced (keeps top 25% of ranked elements with no
    %       replacement)
    %       - if replacement_rank_min = 0.0, then no elements are replaced
	%
    % ngram_list defines ngrams to examine (e.g., [1,2]
    % N-gram counts should match the word_counts CSV file names
	%
    % Define contraction and punctuation splits to examine
    % Splits should match the word_counts CSV file names
    % do_expand_contractions = true; % if true, input data have contractions expanded into multiple words (no_contrxn)
    % do_keep_punctuation = true; % if false, input data have punctuation removed; if true, punctuation is kept as seprate word (no_punctxn)
    %
    % text_processing conditions defines text processing conditions in True/False pairs: 
    %   1. do expand contractions 
    %   2. do keep punctuation
	%
	%
    % experiments_to_run list experiment types (comparisons) to run:
	% nomenclature is group1_v_group2

    more off

    %% Display inputs

    disp(replacement_rank_min)
    disp(ngram_list)
    disp(text_processing_conditions)
    disp(experiments_to_run)
    disp(group1s)
    disp(group2s)

    %% Run experiments
    
    % path to where allotaxonometry is downloaded/installed
    allotax_program_path = '/your_path_here/allotaxonometry';
    
    % --- Make paths robust and add local 'allotax' relative to this script ---
    script_fullpath = mfilename('fullpath');
    if isempty(script_fullpath)
        % When running as a script (not function), fallback to pwd
        script_dir = pwd;
    else
        script_dir = fileparts(script_fullpath);
    end
    
    % Add local relative 'allotax' folder (if present next to this script)
    local_allotax = fullfile(script_dir, 'allotax');
    if isfolder(local_allotax)
        addpath(local_allotax);
    else
        % fallback: try to add by name (keeps original behavior)
        warning('Local ''allotax'' folder not found at %s. Using addpath(''allotax'') fallback.', local_allotax);
        addpath('allotax');
    end
    
    % Add allotaxonometry installation (your existing function)
    allotax_setup(allotax_program_path);
    
    %% Run experiments
    
    exp_split = ''; % exploratory or confirmatory
    
    do_combine_contractions = false; % if false, leave contractions as-is; if true, combine contraction parts into word counts
    do_swap_plot_groups = true; % if true, swap left (LHS) and right (RHS) groups (systems) on plot (any LHS system1 settings are swapped to RHS system2 too)

    % Define alpha values
    % closer to 0: emphasize rare, less frequent words
    % closer to inifinity: emphasive common, more frequent words
    % "increments of α discrete as multiples of 1/12, particularly useful for α ≤ 3/2, 
    % the range of α for which most of the variation in rank-turbulence divergence takes place"
    alpha_list = [0,... 
		1/12,...%0.08
        1/6,... %2/12,...  0.17
        1/4,... %3/12,...  0.25
        1/3,... %4/12,...  0.33
        5/12,... %         0.42
        1/2,... %6/12,...  0.5
        7/12,... %         0.58
        2/3,... %8/12,...  0.67
        3/4,... %9/12,...  0.75
        5/6,... %10/12,... 0.83
        11/12,... %        0.92
        1,... %12/12,...   1.00
        13/12,... %        1.08
        7/6,... % 14/12    1.17
        5/4,... %15/12     1.25
        4/3,... %16/12,... 1.33
        17/12,... %        1.42
        3/2,... %18/12,... 1.5
        2,... %24/12,...   2.0
        3,... %            3.0
        5,... %            5.0
		10,...
        Inf];	
    
    % list groups for pre-loading
    if length(group2s)<1
        group2s = {'storycorps_reference'};
    end
    if length(group1s)<1
        group1s = {'candor','fremic','santa_barbara_corpus','switchboard_corpus','project_gutenberg'};
    end
    
    % Define path to data root
    base_data_path = '/your_path_here/';
    
    % Define path to Zipf-scored words
    global zipf_table
    zipf_table_file = '/your_path_here/zipf_scores.csv';
    zipf_table = load_zipf_table(zipf_table_file,2);
    
    % Define path to named entity replacement dict
    % made using "spacy_ner_identify_transcripts.py"
    global replacement_dict
    replacement_dict_file = '/your_path_here/named_entity_dict.json';
    replacement_dict = load_replacement_dict(replacement_dict_file);


    % Define path to SSA data
    global ssa_table
    ssa_file_path = '/your_path_here/SSA Name Data';
    ssa_files = dir(fullfile(ssa_file_path,'yob*.txt'));
     % load multiple files into table
    file_count = length(ssa_files);
    ssa_table = table;
    for i = 1:file_count
        ssa_table = [ssa_table;readtable(fullfile(ssa_file_path,ssa_files(i).name))];
    end
    [~, ind] = unique(ssa_table(:, 1), 'rows');
    ssa_table = ssa_table(ind,:);
    ssa_table.Var1 = lower(ssa_table.Var1);
    
    
    % Define path to table of famous names
    % Laouenan, M., Bhargava, P., Eyméoud, JB. et al. A cross-verified database of notable people, 3500BC-2018AD. Sci Data 9, 290 (2022). https://doi.org/10.1038/s41597-022-01369-4
    global famous_table
    famous_table_file = '/your_path_here/cross-verified-database.csv';
    famous_table = load_famous_table(famous_table_file);
    
    % Preload all word count data
    disp(['preloading from ' base_data_path ' for ' exp_split ' split'])
    data_cache = preload_group_data(group1s, group2s, ngram_list, text_processing_conditions, exp_split, base_data_path);
    fields = fieldnames(data_cache);
    disp(fields);
    

    disp(experiments_to_run)
    %%
    for i = 1:length(text_processing_conditions)
        do_expand_contractions = text_processing_conditions{i}(1);
        do_keep_punctuation = text_processing_conditions{i}(2);
    
        for group_index = 1:length(group1s)
            group1_name = group1s{group_index};
            disp(group1_name)
            if strcmp(group1_name,'storycorps_reference')
                group1_label = 'StoryCorps';
            else
                group1_label = group1_name;
            end

            for group2_index = 1:length(group2s)
                group2_name = group2s{group2_index};
				disp(group2_name)
                if strcmp(group2_name,'candor')
                    group2_label = 'CANDOR';
                elseif strcmp(group2_name,'fremic')
                    group2_label = 'FreMIC';
                elseif strcmp(group2_name,'santa_barbara_corpus')
                    group2_label = 'Santa Barbara Corpus';
                elseif strcmp(group2_name,'switchboard_corpus')
                    group2_label = 'Switchboard';
                elseif strcmp(group2_name,'project_gutenberg')
                    group2_label = 'Project Gutenberg';
                else
                    group2_label = group2_name;
                end

                % name = strcat(group1_name,'_v_',group2_name);
                name = strcat(group1_label,'_v_',group2_label);
                
                freq_path = fullfile(base_data_path,group2_name,'word_counts'); % path to word_counts CSV data
                output_path = fullfile(base_data_path,group2_name,'allotaxonographs'); % path to save output figures
                disp(output_path)
                run_experiment(freq_path, output_path, exp_split, group1_name, group2_name, ...
                   group1_label, group2_label, ngram_list, ...
                   do_expand_contractions, do_keep_punctuation, ...
                   alpha_list, do_combine_contractions, replacement_rank_min,... 
				   do_swap_plot_groups, ...
                   data_cache);
             end
        end
    end
end

%%
function table_data = get_group_data(data_cache, group, cond_str, ngram_count)
    ngram_field = matlab.lang.makeValidName(strcat('ngram_', num2str(ngram_count)));
    if isfield(data_cache.(cond_str), group) && isfield(data_cache.(cond_str).(group), ngram_field)
        table_data = data_cache.(cond_str).(group).(ngram_field);
    else
        table_data = table(); % return empty table if not found
    end
end


function data_cache = preload_group_data(group1_names, group2_names, ngram_list, text_processing_conditions, exp_split, base_path)
% Load the comparison data into a struct. 
% The way the data are organized:
%   - Elements are added to the structure if they are listed in the "group1s"
%   cell array
%   Elements are added to the structure if they are a combination of a
%   "group1s" string and a "group2s" string
    data_cache = struct();
    for cond_index = 1:length(text_processing_conditions)
        do_expand_contractions = text_processing_conditions{cond_index}(1);
        do_keep_punctuation = text_processing_conditions{cond_index}(2);
        
        contraction_str = ternary(do_expand_contractions, '_no_contrxn', '_w_contrxn');
        punc_str = ternary(do_keep_punctuation, '_w_punctxn', '_no_punctxn');
        cond_str = strcat('cond_', contraction_str, punc_str);
        
        for i = 1:length(group1_names)
            group1 = group1_names{i};
            group1_upper = upper(group1);
			group1_label = group1;
            for ngram = ngram_list
                ngram_str = strcat('_', num2str(ngram), 'gram');
                % look for group1 data

                filename = strcat('*', exp_split, ngram_str, contraction_str, punc_str, '.csv');
                search_path = fullfile(base_path, group1, 'word_counts');

                file_list = dir(fullfile(search_path, filename));
                if isempty(file_list)
                    continue;
                end
                % Use first match
                file_path = fullfile(file_list(1).folder, file_list(1).name);
                try
                    T = readtable(file_path);
                    head(T)
                    T.word = cellfun(@(x) replace_punctuation(x,'whole_string'), T.word, 'UniformOutput', false);
                    key = strcat('cond_', contraction_str, punc_str);
                    ngram_field = matlab.lang.makeValidName(strcat('ngram_', num2str(ngram)));
                    disp(ngram_field)
                    if ~isfield(data_cache, key)
                        data_cache.(key) = struct();
                    end
                    if ~isfield(data_cache.(key), group1)
                        data_cache.(key).(group1) = struct();
                    end
                    data_cache.(key).(group1).(ngram_field) = T;
                    disp(['Success loading file for ', group1]);
                catch
                    fprintf('Failed to read file for %s\n', group1);
                    disp(file_path);
                end

                % look for group2 data
                for j = 1:length(group2_names)
                    group2 = group2_names{j};
                    group2_upper = upper(group2);

                    for ngram = ngram_list
                        ngram_str = strcat('_', num2str(ngram), 'gram');
                        filename = strcat('*', exp_split, ngram_str, contraction_str, punc_str, '.csv');
                        search_path = fullfile(base_path, group2, 'word_counts');
                        file_list = dir(fullfile(search_path, filename));
                        if isempty(file_list)
                            continue;
                        end
                        % Use first match
                        file_path = fullfile(file_list(1).folder, file_list(1).name);
						group2_label = group2;
                        try
                            T = readtable(file_path);
                            T.word = cellfun(@(x) replace_punctuation(x,'whole_string'), T.word, 'UniformOutput', false);
                            key = strcat('cond_', contraction_str, punc_str);
                            ngram_field = matlab.lang.makeValidName(strcat('ngram_', num2str(ngram)));
                            if ~isfield(data_cache, key)
                                data_cache.(key) = struct();
                            end
                            if ~isfield(data_cache.(key), group2_label)
                                data_cache.(key).(group2_label) = struct();
                            end
                            data_cache.(key).(group2_label).(ngram_field) = T;
                            disp(['Success loading file for ', group2]);
                        catch
                            fprintf('Failed to read file for %s\n', group2);
                            disp(file_path)
                        end
                    end
                end
            end
        end
    end
end

function result = ternary(condition, true_val, false_val)
    if condition
        result = true_val;
    else
        result = false_val;
    end
end

%% MAIN FUNCTION

function run_experiment(freq_path, output_path, exp_split, ...
    group1_name, group2_name, group1_label, group2_label, ...
    ngram_list, do_expand_contractions, do_keep_punctuation, ...
    alpha_list, do_combine_contractions, replacement_rank_min, ...
	do_swap_plot_groups, ...
    data_cache)
	% Main function to process all allotaxonograph comparisons
    
    %% Create settings file 
    % add required information (function did not work without these inputs)
    settings = struct();
    settings.system1_name=group1_label; % storycorps reference
    settings.system2_name=group2_label;
    settings.topNdeltasum='all';
    settings.max_plot_string_length=16;
    settings.max_shift_string_length=16;
    settings.topNhistogram = 40;
    % add optional information
    settings.typename = 'word';
    settings.instrument = 'rank divergence'; % Specify calculation of divergence given alpha
	settings.topNshift = 40;
    settings.imageformat.type='png'; % png or pdf
	settings.turbulencegraph.labels='on'; % whether to include the word labels on the turbulence graph 
    settings.fontscale=0.9;% scale font smaller 
	loadcolors;
	% System 1 color
	settings.system1_color=colors.paleblue; % pale blue (storycorps_reference)
	% System 2 color
	settings.system2_color=colors.lightgrey; % light gray (project gutenberg)
    settings.save_fig_file=true; % save a copy of the figure as matlab .fig file

    disp(group1_label)
    disp(group2_label)
    
    min_scale_of_data = 316; % sufficient scale includes at least 10^2.5 (31t6) unique types
    
    %% Prepare for saving outputs
    if ~isfolder(output_path)
       mkdir(output_path)
    end
    
    %% Create allotax plots for every prompt
    
    cd(output_path) % change directory to where output should be saved
    if ~isfolder(fullfile(output_path,'figallotaxonometer9000'))
        mkdir(fullfile(output_path,'figallotaxonometer9000')) % make folder if it does not exist
    end
    if ~isfolder(fullfile(output_path,'topNdata'))
        mkdir(fullfile(output_path,'topNdata')) % make folder if it does not exist
    end  
    
    % Create contraction/punctuation string for filename
    if do_expand_contractions
        contraction_str = '_no_contrxn';
    else
        contraction_str = '_w_contrxn';
    end
    if do_keep_punctuation
        punc_str = '_w_punctxn';
    else
        punc_str = '_no_punctxn';
    end
    
    % Inside run_experiment(), after contraction_str and punc_str are defined:
    cond_str = strcat('cond_', contraction_str, punc_str);
    disp(cond_str)

    for ngram_count = ngram_list % Loop through ngram word counts
        
        % Retrieve preloaded group data
        disp(group1_name)
        group1_data = get_group_data(data_cache, group1_name, cond_str, ngram_count);
        disp(height(group1_data))

        disp(group2_name)
        group2_data = get_group_data(data_cache, group2_name, cond_str, ngram_count);
        disp(height(group2_data))
        
        if height(group2_data)==0 || height(group1_data)==0
            disp('did not preload data for this comparison')
            continue
        end
        % Make n-gram string for filenames
        ngram_str = strcat('_',num2str(ngram_count),'gram');
        disp(ngram_str)

       % combine contraction parts (m->am, re->are, etc.)
        if do_combine_contractions
            fprintf('Combining contraction parts...\n');
            group1_data = combine_contraction_parts(group1_data);
            group2_data = combine_contraction_parts(group2_data);
        end
    
        % Store group 1 data into allotax structure
        elements1.types = group1_data.word;
        elements1.counts = group1_data.count;
        
        if height(group1_data)<min_scale_of_data
            fprintf('Not enough group data to process %s',group1_file)
        end
    
        % Store group 2 data into allotax structure
        elements2.types = group2_data.word;
        elements2.counts = group2_data.count;
        
        if height(group2_data)<min_scale_of_data
            fprintf('Not enough group data to process %s',group2_file)
        end

		% Swap system 1 and system 2 data
		if do_swap_plot_groups
			disp('Swapping groups for plotting LHS --> RHS (and vice versa)')
			% swap elements
			elements1_backup = elements1;
			elements1 = elements2;
			elements2 = elements1_backup;
			% swap settings
			field_names = fieldnames(settings);
			for field_index = 1:numel(field_names)
				field=field_names{field_index};
				if contains(field,'system1')
					disp(field)
					system2_field = strrep(field,'system1','system2');
					disp(system2_field)
					system1_backup = settings.(field);
					settings.(field) = settings.(system2_field);
					settings.(system2_field) = system1_backup;
					fprintf('Swapped %s to %s (and vice versa)',field,system2_field)
				end
			end
		end

        % Calculate the ranks
        mixedelements = combine_distributions(elements1,elements2);
        
        % only replace words that are below X rank (in percent or integer rank)
        [mixedelements,~,replacement_rank_percent] = clean_combined_distributions(mixedelements,replacement_rank_min);

        % Create allotax figure
        disp('Creating allotax')
        disp(pwd)
        for alpha_index = 1:length(alpha_list)
            settings.alpha = alpha_list(alpha_index);
            output_file = strcat(exp_split,'_', ngram_str, contraction_str, punc_str, '_', ... 
                'alpha', ...
                num2str(alpha_list(alpha_index), '%.2f'), '_', ... 
                'replace-rank',...
                num2str(replacement_rank_percent, '%.2f'));
            disp([' ... ' output_file])
            things = figallotaxonometer9000_basic_mods(mixedelements, ...
                output_file,...
                settings);
            % Save out things
            save_out_things(things,output_file)
            disp(things.divergence_score)
        end
    
    end
end

%% FUNCTIONS

function allotax_setup(allotax_program_path)
    
    % Run genpath to generate a path to all directories in the folder
    paths_to_add = genpath(allotax_program_path);
    % Use regular expressions to clear paths we do not want to include
    base_path = regexprep(allotax_program_path,'/allotaxonometry','');
    paths_to_add = regexprep(paths_to_add,[base_path,'[^:]?/.git.?:'],'','all');
    paths_to_add = regexprep(paths_to_add,[base_path,'/archive.*?:'],'','all');
    % Add the results to MATLABs existing paths
    addpath(paths_to_add)
    % path % print out a list of current paths acecssible to MATLAB
    
end

function my_table = combine_contraction_parts(my_table)
% Combine contractions with their full-word counterparts.
%
% Created 6/24/24 by DJ.
% 2/12/2025 Modified variable names (AO)
% 2/12/2025 Deleted row of my_table to remove contractions (AO)
contractions = {'m','re','ve'};
fulls = {'am','are','have'};

for i = 1:length(contractions)
    contraction_index = strcmp(my_table.word,contractions{i});
    full_index = ismember(my_table.word,fulls{i});
    if ~any(contraction_index) || ~any(full_index)
        continue
    end
    my_table.count(full_index) = my_table.count(full_index) + my_table.count(contraction_index);
    % remove contraction from the table
    my_table(contraction_index,:)=[];
end

end

function zipf_table = load_zipf_table(file,zipf_cutoff)
	% Build table of words with high frequency using Zipf scores
    % van Heuven, W.J.B., Mandera, P., Keuleers, E., & Brysbaert, M. (2014). SUBTLEX-UK: A new and improved word frequency database for British English. The Quarterly Journal of Experimental Psychology, 67, 1176-1190. https://doi.org/10.1080/17470218.2013.850521
    % Zipf scale goes from 1 (lowest frequency) to 7 (highest frequency)
    % use zipf_cutoff=1 to keep all zipf-scored words
    % use zipf_cutoff=7 to remove all zipf-scored words
    % Example: zipf_cutoff=2 keeps all words with zipf values greater than 2 and up to 7 (higher frequency words)
    % Example: zipf_cutoff=5 keeps all words with zipf values from 6 to 7 (highest frequency words)
    global zipf_table
    % load csv
    zipf_table = readtable(file);
    % only keep words that have higher frequnecy than cutoff
    zipf_table = zipf_table(zipf_table.Zipf_value>zipf_cutoff,:);
end

function dict = clean_replacement_dict(dict)
    % clean name replacement dictionary to avoid removing non-names
    % remove any words from the replacement dict that occur with high
    % frequency in English
    global zipf_table
    normal_words = zipf_table.Word(:);
    is_word_field = isfield(dict,normal_words);
    dict = rmfield(dict,normal_words(is_word_field));
    % remove any words that are really short (non-informative,
    % non-identifying)
    current_words = fieldnames(dict);
    is_short_field = strlength(current_words)<3;
    dict = rmfield(dict,current_words(is_short_field)); 
end

function replacement_dict = load_replacement_dict(file)
	% Load pre-defined replacement dictionary
	% Dictionary maps words to standardized replacement term
    global replacement_dict
    % Load JSON file
    jsonText = fileread(file);
    % Decode JSON into a MATLAB structure
    replacement_dict = jsondecode(jsonText);
    replacement_dict = clean_replacement_dict(replacement_dict);
end

function famous_table = load_famous_table(file)
	% Load table of famous names
    global famous_table
    % Load CSV
    full_table = readtable(file,'Encoding','windows-1252');
    % Process every name using for loop (different number of delimiters
    % across names)
    [first_name, last_name, full_name] = deal(cell(height(full_table),1));
    for i = 1:height(full_table)
        tmp = split(lower(full_table.name{i}),'_'); 
        first_name{i} = tmp{1};
        last_name{i} = tmp{end};
        full_name{i} = replace(full_table.name{i},'_',' ');
    end
    famous_table = table(first_name,last_name,full_name);
end 

function new_str = replace_identifiers_by_dict(str)
	% Replace string with a placeholder 
	% Uses SSA data, famous names data, and pre-defined replacement dict
    global replacement_dict famous_table ssa_table
    if contains(str,'_') % process ngram strings separate
        str_array = split(str,'_');
    else
        str_array = {char(str)}; % process 1-gram string as a whole
    end
    for i = 1:length(str_array)
        sub_str = str_array{i};
        add_backin="";
        if contains(sub_str,"'s")
            add_backin="'s";
            sub_str = regexprep(sub_str,add_backin,'');
        end
        if any(ismember(ssa_table.Var1,sub_str))
            str_array{i} = char("***" + add_backin);
        elseif isfield(replacement_dict,sub_str) && ~any(ismember(famous_table.last_name,sub_str))
            str_array{i} = char("***" + add_backin);
        end
    end
    new_str = strjoin(str_array,'_');
end

function [mixedelements, start_rank, start_rank_percent] = clean_combined_distributions(mixedelements,min_rank)
    % Replace possible name identifiers with placeholders
	% Words/elements are replaced if they have a rank larger or equal to min_rank
	% where larger ranks are less frequent words.
	
	% Note that when mixedelements is made, the types for 1 and 2 are the
    % same, so mixed mixedelements(2).types = mixedelements(1).types
    % but mixedelements(1).ranks does not equal mixedelements(2).ranks

    % "min_rank" variable is given as a percent (proportion) of all ranks
    % or as an integer (rank) of maximum rank for either corpus

    % All elements below the specified rank are replaced
    % - Elements below the top X percent of ranks are replaced
    % - Elements below rank X are replaced

    % examples, assuming there are 1000 ranks, ordered from 1 (highest rank) to 1000 (lowest rank):
    % - if min_rank = 1.0, then start_rank = 1:
    %       elements with ranks from 1 to 1000 are replaced
    % - if min_rank = 0.75, then start_rank = 751:
    %       elements with ranks from 751 to 1000 are replaced
    %       (keeps top 75% of ranked elements without replacement)
    % - if min_rank = 0.25, then start_rank = 251:
    %       elements with ranks from 251 to 1000 are replaced
    %       (keeps top 25% of ranked elements without replacement)
    % - if min_rank = 0, then start_rank = 1001:
    %       no elements are replaced
    % - if min_rank = 1, then start_rank = 1:
    %       elements with ranks from 1 to 1000 are replaced
    % - if min_rank = 751, then start_rank = 751:
    %       elements with ranks from 751 to 1000 are replaced
    % - if min_rank = 1000, then start_rank = 1000:
    %       element with rank 1000 is replaced
    
    % Make deep copy 
    mixedelements(2).types = mixedelements(1).types(:);

    max_rank = int32(max([mixedelements(1).ranks;mixedelements(2).ranks])); % round max ranking to whole number integer

    if min_rank<1
        min_rank_type='percent';
        start_rank = int32(min_rank*max_rank);
        start_rank_percent = min_rank;
    else
        min_rank_type='int';
        start_rank = min_rank;
        start_rank_percent = min_rank/max_rank;
    end

    if (start_rank > max_rank) || (start_rank < 1)
        disp(['Cannot replace any identifiers for ' num2str(start_rank) ' rank out of ~' num2str(max_rank) ' ranks'])
        start_rank = max_rank;
        start_rank_percent = 1.0;
        return
    end

    disp(['Replacing identifiers by dict starting at rank ' num2str(start_rank) ' out of ~' num2str(max_rank) ' ranks'])

    % sort mixedelement ranks
    for k = 1:2
        [~,sorted_indexes] = sort(mixedelements(k).ranks);
        replacement_indexes = sorted_indexes(start_rank:length(sorted_indexes));
        for j = 1:length(replacement_indexes)
            index = replacement_indexes(j);
            mixedelements(k).types{index,1} = char(replace_identifiers_by_dict(string(mixedelements(k).types{index,1}))); 
        end
    end
    
    % plot to check
    figure;
    hold on;
    
    colors = {'b','r'}; % blue for group 1, red for group 2
    legend_entries = {};
    
    for k = 1:2
        % Get all ranks
        ranks = mixedelements(k).ranks;
        
        % Mark which ranks were replaced
        is_replaced = false(size(ranks));
        [~, sorted_indexes] = sort(ranks);
        replacement_indexes = sorted_indexes(start_rank:end);
        is_replaced(replacement_indexes) = true;
        
        % Scatter plot: x = rank, y = group index
        scatter(find(~is_replaced), k*ones(sum(~is_replaced),1), 36, colors{k}, 'filled', 'MarkerFaceAlpha',0.5);
        scatter(find(is_replaced), k*ones(sum(is_replaced),1), 36, colors{k}, 'x'); % mark replaced with 'x'
        
        legend_entries{end+1} = ['Group ' num2str(k) ' kept'];
        legend_entries{end+1} = ['Group ' num2str(k) ' replaced'];
    end
    
    xlabel('Item index (sorted by rank)');
    ylabel('Group');
    yticks([1 2]);
    title('Visualization of Replaced vs Retained Items');
    legend(legend_entries);
    grid on;

    % Set x-axis to log scale
    set(gca, 'XScale', 'log')
    
    % Save figure
    saveas(gcf, fullfile(pwd, strcat('replaced_items_plot_',num2str(min_rank),'.png')));
	close all;
    disp(fullfile(pwd, strcat('replaced_items_plot_',num2str(min_rank),'.png')));

end

function str = replace_identifiers(str)
    % Replace punctuation with strings 
    blacklist = {'ursula','sandra','keith','arvin','tanya','matt',...
        'eric','steve','regina','ellen','timothy','stan','adina',...
        'hannah','devon','adil','dave','linda','abilene','thomas',... 
        'pamela','matthew'}; % same v diff
    
    % randomize order (without a preceding call to rng, this will make the 
    % assignment anonymous at the expense of reproducibility.)
    blacklist = blacklist(randperm(length(blacklist)));
    name_values = randi([1,100000],length(blacklist),1); % name assignment random every time, so keeping index values random, too

    % replace with placeholder for an anonymized figure    
    % Iterate over the blacklist and replace full words only
    for item_index = 1:length(blacklist)
        name = blacklist{item_index};
        value = name_values(item_index);

        % Regex pattern ensuring word boundaries (including possessive 's)
        str_temp = strrep(str,'_',' '); % temporarily replace underscores with spaces to make regexrep pattern search easier
        pattern = sprintf('(?<![\\w])%s(?![\\w])|(?<![\\w])%s''s(?![\\w])', name, name);
        replacement = sprintf('_name%d_', value);
        
        % Perform the replacement using regexprep
        str_temp = regexprep(str_temp,pattern,replacement,'ignorecase');
        str = strrep(str_temp, ' ', '_'); % reapply underscores where we made spaces
    end

end

function save_out_things(things,file)

    % get divergence contributions
    data = struct2cell(things.ranks);
    Data = struct2table(things.ranks);
    writetable(Data,fullfile('topNdata',[file,'.csv']));

end