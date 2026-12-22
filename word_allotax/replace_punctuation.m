% Functions to replace punctuation characters with placholders before creating allotax figures
% 
% UPDATES:
% - 12/22/2026 (AO): created public release version

function str = replace_punctuation(str,string_type)
	% Replace punctuation in strings
    if strcmp(string_type,'in_string')
        str = replace_punctuation_in_string(str);
    elseif strcmp(string_type,'whole_string')
        str = replace_punctuation_string(str);
    end

end

function str = replace_punctuation_in_string(str)
    % Replace punctuation with strings (for use before jsondecode)
    
    str = strrep(str,'.','_period_');
    str = strrep(str,',','_comma_'); % set all commas to a placeholder
    str = strrep(str,'_comma_ ',', '); % set json commas (outside quotes) back to ,
    str = strrep(str,'":"','"_colon_"');
    str = strrep(str,';','_semicolon_');
    str = strrep(str,'!','_exclamation_');
    str = strrep(str,'?','_question_');
    str = strrep(str,'\''','_slashapostrophe_');
    str = strrep(str,'\"','_quote_'); % swap out only slash-quotes 
    str = strrep(str,'"','_quote_'); % added 2/25/2025 AO: why require newline character?
    str = strrep(str,'''','_apostrophe_');
    str = strrep(str,"'",'_apostrophe_');% added 2/25/2025 AO: why require multiple apostrophe?
    str = strrep(str,'-','_hyphen_');
    str = strrep(str,'$','_dollar_');
    str = strrep(str,'\\','_slash_');
    str = strrep(str,'&','_ampersand_');
    str = strrep(str,'%','_percent_');
    str = strrep(str,'+','_plus_');
    str = strrep(str,'(','_openparentheses_');
    str = strrep(str,')','_closeparentheses_');
    str = strrep(str,'*','_asterisk_');
    str = strrep(str,'"_"','_underscore_');
    str = strrep(str,'\u2013','_endash_');
    str = strrep(str,'\u2014','_emdash_');
    str = strrep(str,'\u2044','_slash_');
    str = strrep(str,'\u226b','_muchgreater_');
    str = strrep(str,'\u2026','_ellipsis_');
    str = strrep(str,'\u00bf','_invertedquestion_');
    str = strrep(str,'\ufffd','_unknown_');
    str = strrep(str,'\u00e0','a'); % a with an accent - in middle of word so has no quotes around.
    str = strrep(str,'\u00e1','a'); % a with an accent - in middle of word so has no quotes around.
    str = strrep(str,'\u00e4','a'); % a with an accent - in middle of word so has no quotes around.
    str = strrep(str,'\u00e5','a'); % a with an accent - in middle of word so has no quotes around.
    str = strrep(str,'\u00e7','c'); % c with an accent - in middle of word so has no quotes around.
    str = strrep(str,'\u00e8','e'); % e with an accent - in middle of word so has no quotes around.
    str = strrep(str,'\u00e9','e'); % e with an accent - in middle of word so has no quotes around.
    str = strrep(str,'\u00eb','e'); % e with an accent - in middle of word so has no quotes around.
    str = strrep(str,'\u00ec','i'); % e with an accent - in middle of word so has no quotes around.
    str = strrep(str,'\u00ee','i'); % e with an accent - in middle of word so has no quotes around.
    str = strrep(str,'\u00ef','i'); % e with an accent - in middle of word so has no quotes around.
    str = strrep(str,'\u00f1','n'); % n with a tilde - in middle of word so has no quotes around.
    str = strrep(str,'\u00f2','o'); % o with an accent - in middle of word so has no quotes around.
    str = strrep(str,'\u00f3','o'); % o with an accent - in middle of word so has no quotes around.
    str = strrep(str,'\u00f6','o'); % o with an accent - in middle of word so has no quotes around.
    str = strrep(str,'\u00f8','o'); % o with an accent - in middle of word so has no quotes around.
    str = strrep(str,'\u00fa','u'); % u with an accent - in middle of word so has no quotes around.
    str = strrep(str,'\u00fc','u'); % u with an accent - in middle of word so has no quotes around.
    str = strrep(str,'\u010d','c'); % c with an accent - in middle of word so has no quotes around.
    str = strrep(str,'\u015b','s'); % s with an accent - in middle of word so has no quotes around.
    str = strrep(str,'\u2011','-'); % hyphen
end

function str = replace_punctuation_string(str)
    % Replace punctuation with strings only if the whole string matches
    
    replacements = {'.', '_period_';
                    ',', '_comma_';
                    ':', '_colon_';
                    ';', '_semicolon_';
                    '!', '_exclamation_';
                    '?', '_question_';
                    '\''', '_slashapostrophe_';
                    '"', '_quote_';
                    "'", '_apostrophe_';
                    '-', '_hyphen_';
                    '$', '_dollar_';
                    '\\', '_slash_';
                    '&', '_ampersand_';
                    '%', '_percent_';
                    '+', '_plus_';
                    '(', '_openparentheses_';
                    ')', '_closeparentheses_';
                    '*', '_asterisk_';
                    '"_"', '_underscore_';
                    '–', '_endash_';
                    '—', '_emdash_';
                    '⁄', '_slash_';
                    '≫', '_muchgreater_';
                    '…', '_ellipsis_';
                    '¿', '_invertedquestion_';
                    '�', '_unknown_';
                    'à', 'a';
                    'á', 'a';
                    'ä', 'a';
                    'å', 'a';
                    'ç', 'c';
                    'è', 'e';
                    'é', 'e';
                    'ë', 'e';
                    'ì', 'i';
                    'î', 'i';
                    'ï', 'i';
                    'ñ', 'n';
                    'ò', 'o';
                    'ó', 'o';
                    'ö', 'o';
                    'ø', 'o';
                    'ú', 'u';
                    'ü', 'u';
                    'č', 'c';
                    'ś', 's';
                    '‑', '-'};

    % Iterate over the replacement list and apply only if the whole string matches
    for i = 1:size(replacements, 1)
        if strcmp(str, replacements{i, 1})
            str = replacements{i, 2};
            return;
        end
    end
end