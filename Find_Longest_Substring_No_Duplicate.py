def find_duplicate_characters(s):
    # Dictionary to keep track of character frequencies
    char_counts = {}
    for char in s:
        # Increment count if char exists, else set to 1
        char_counts[char] = char_counts.get(char, 0) + 1

    # Collect characters that appear more than once
    duplicate_chars = []
    for char, count in char_counts.items():
        if count > 1:
            duplicate_chars.append(char)
    return duplicate_chars


def longest_substring(s):
    # Find all duplicate characters in the input string
    ref_list = find_duplicate_characters(s)

    # Temporary string to build substrings
    ref_string = ""

    # Store all candidate substrings
    final_list = []

    # Keep track of duplicate characters already seen
    blank_list = []

    # Edge case: if input is empty, just return it
    if not s:
        return s

    # Iterate over each character in the input string
    for element in s:
        # If character is not a duplicate
        if element not in ref_list:
            # If it's the last char, append current substring + element
            if element == s[-1]:
                final_list.append(ref_string + element)
            else:
                # Otherwise, keep extending the substring
                ref_string = ref_string + element

        # If character is a duplicate and hasn't been seen before
        elif element in ref_list and element not in blank_list:
            # Close off current substring and add it to results
            final_list.append(ref_string + element)

            # Mark this duplicate as seen
            blank_list.append(element)

            # Reset substring, starting from this duplicate
            ref_string = element

        # If character is not duplicate but also happens to be last one
        elif element not in ref_list and element == s[-1]:
            final_list.append(ref_string + element)

    # Find the maximum length among all substrings
    max_len = 0
    for str_val in final_list:
        if len(str_val) > max_len:
            max_len = len(str_val)

    # Print input string for clarity
    print(f"Input : {s}")

    # Print all substrings that match the max length
    for str_val in final_list:
        if len(str_val) == max_len:
            print(f"Output: {str_val}, Length: {len(str_val)}")


# Example test run
longest_substring('AABBCCD')
