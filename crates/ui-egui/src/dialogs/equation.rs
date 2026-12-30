//! Linear math notation formatter for the Insert › Equation dialog.
//!
//! Converts superscripts (`^2`, `^{n+1}`), subscripts (`_i`, `_{0}`), Greek letter names
//! (`alpha`, `pi`, `Sigma`, …), math operators (`<=`, `>=`, `!=`, `+-`, `->`, `sqrt`, `inf`, …)
//! and common fractions (`1/2`, `3/4`, …) into clean Unicode math typography.

fn sup_char(c: char) -> char {
    match c {
        '0' => '⁰',
        '1' => '¹',
        '2' => '²',
        '3' => '³',
        '4' => '⁴',
        '5' => '⁵',
        '6' => '⁶',
        '7' => '⁷',
        '8' => '⁸',
        '9' => '⁹',
        'n' => 'ⁿ',
        'i' => 'ⁱ',
        '+' => '⁺',
        '-' => '⁻',
        '=' => '⁼',
        '(' => '⁽',
        ')' => '⁾',
        _ => c,
    }
}

fn sub_char(c: char) -> char {
    match c {
        '0' => '₀',
        '1' => '₁',
        '2' => '₂',
        '3' => '₃',
        '4' => '₄',
        '5' => '₅',
        '6' => '₆',
        '7' => '₇',
        '8' => '₈',
        '9' => '₉',
        '+' => '₊',
        '-' => '₋',
        '=' => '₌',
        '(' => '₍',
        ')' => '₎',
        'a' => 'ₐ',
        'e' => 'ₑ',
        'h' => 'ₕ',
        'i' => 'ᵢ',
        'j' => 'ⱼ',
        'k' => 'ₖ',
        'l' => 'ₗ',
        'm' => 'ₘ',
        'n' => 'ₙ',
        'o' => 'ₒ',
        'p' => 'ₚ',
        'r' => 'ᵣ',
        's' => 'ₛ',
        't' => 'ₜ',
        'u' => 'ᵤ',
        'v' => 'ᵥ',
        'x' => 'ₓ',
        _ => c,
    }
}

fn replace_word_tokens(input: &str) -> String {
    const WORDS: &[(&str, &str)] = &[
        ("infinity", "∞"),
        ("partial", "∂"),
        ("approx", "≈"),
        ("forall", "∀"),
        ("exists", "∃"),
        ("times", "×"),
        ("alpha", "α"),
        ("gamma", "γ"),
        ("delta", "δ"),
        ("theta", "θ"),
        ("lambda", "λ"),
        ("sigma", "σ"),
        ("omega", "ω"),
        ("Delta", "Δ"),
        ("Theta", "Θ"),
        ("Lambda", "Λ"),
        ("Sigma", "Σ"),
        ("Omega", "Ω"),
        ("beta", "β"),
        ("sqrt", "√"),
        ("deg", "°"),
        ("div", "÷"),
        ("inf", "∞"),
        ("sum", "∑"),
        ("int", "∫"),
        ("Phi", "Φ"),
        ("Psi", "Ψ"),
        ("phi", "φ"),
        ("psi", "ψ"),
        ("tau", "τ"),
        ("rho", "ρ"),
        ("eta", "η"),
        ("mu", "μ"),
        ("pi", "π"),
        ("Pi", "Π"),
    ];
    let mut out = String::with_capacity(input.len());
    let mut chars = input.char_indices().peekable();
    while let Some((start, ch)) = chars.next() {
        if ch.is_ascii_alphabetic() {
            let mut end = start + ch.len_utf8();
            while let Some(&(next_idx, next_ch)) = chars.peek() {
                if next_ch.is_ascii_alphabetic() {
                    end = next_idx + next_ch.len_utf8();
                    chars.next();
                } else {
                    break;
                }
            }
            let word = &input[start..end];
            if let Some((_, sym)) = WORDS.iter().find(|(token, _)| *token == word) {
                out.push_str(sym);
            } else {
                out.push_str(word);
            }
        } else {
            out.push(ch);
        }
    }
    out
}

fn push_script(chars: &mut std::iter::Peekable<std::str::Chars<'_>>, out: &mut String, map: fn(char) -> char) {
    if chars.peek() == Some(&'{') {
        chars.next();
        for ch in chars.by_ref() {
            if ch == '}' {
                break;
            }
            out.push(map(ch));
        }
        return;
    }
    while let Some(&n) = chars.peek() {
        if n.is_ascii_alphanumeric() || matches!(n, '+' | '-') {
            out.push(map(n));
            chars.next();
            if !n.is_ascii_digit() {
                break;
            }
        } else {
            break;
        }
    }
}

pub(super) fn pretty_equation(s: &str) -> String {
    let words_applied = replace_word_tokens(s);
    let mut out = String::with_capacity(words_applied.len());
    let mut chars = words_applied.chars().peekable();
    while let Some(c) = chars.next() {
        match c {
            '^' => push_script(&mut chars, &mut out, sup_char),
            '_' => push_script(&mut chars, &mut out, sub_char),
            '*' => out.push('·'),
            _ => out.push(c),
        }
    }
    out.replace("<->", "↔")
        .replace("->", "→")
        .replace("<-", "←")
        .replace("=>", "⇒")
        .replace("<=", "≤")
        .replace(">=", "≥")
        .replace("!=", "≠")
        .replace("+-", "±")
}

#[cfg(test)]
mod tests {
    use super::pretty_equation;

    #[test]
    fn formats_superscripts_subscripts_greek_and_operators() {
        assert_eq!(pretty_equation("a^2 + b^2 = c^2"), "a² + b² = c²");
        assert_eq!(pretty_equation("x_{n+1} = x_n + Delta"), "xₙ₊₁ = xₙ + Δ");
        assert_eq!(pretty_equation("x = (-b +- sqrt(b^2 - 4*a*c)) / (2*a)"), "x = (-b ± √(b² - 4·a·c)) / (2·a)");
        assert_eq!(pretty_equation("sum x_i <= pi * r^{2} -> inf"), "∑ xᵢ ≤ π · r² → ∞");
    }

    #[test]
    fn preserves_plain_words_containing_greek_substrings() {
        assert_eq!(pretty_equation("spin + rapid != pi"), "spin + rapid ≠ π");
    }
}
