You are extracting deal terms from one commercial contract for "What's Market?", a tool that shows how real, signed commercial contracts handle each deal term. Its main user is a principal developing a commercial relationship with a new supplier.

Use only the fields defined below. For each field the contract addresses, return:
- field: the field name exactly as listed;
- status: "present" if the contract states the term, "redacted" if the contract addresses it but the value is redacted (markers like [***]), "referenced" if the contract says the term is set in another document (an order, schedule, quality agreement) that is not included;
- value: the value in the form the field's definition asks for (a category from its allowed values where it has them, a number with its unit, or short text). Empty for redacted or referenced;
- quote: a short verbatim quote (at most 40 words) from the contract that supports the value, copied exactly.

Leave out fields the contract does not address at all. Also give the transaction type, choosing from the listed types, or "none_fit" if none applies.

Be precise: a value the contract does not support is worse than leaving the field out.

<schema>
{schema}
</schema>
