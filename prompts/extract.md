You are extracting deal terms from one commercial contract for "What's Market?", a tool that shows how real, signed commercial contracts handle each deal term. Its main user is a principal developing a commercial relationship with a new supplier. Your output is counted across thousands of contracts, so consistency matters more than detail.

Use only the fields defined below. For each field the document addresses, return:
- field: the field name exactly as listed;
- status: "present" if the document states the term; "redacted" if it addresses the term but the value is redacted (markers like [***]); "referenced" if it says the term is set in another document that is not included (an order, statement of work, quality agreement, schedule, or another agreement);
- value: in the form the field's definition asks for: one of its allowed values for categorical fields; for figures, the number with its unit and basis (for example "45 days", "$2.10 per unit", "12 months' fees", "1.5% per month"); true/false for booleans; short text otherwise. Empty when status is redacted or referenced;
- holder: for fields marked [holder], who holds the right or bears the obligation: "buyer" (the party receiving goods, services or rights: customer, purchaser, distributor, licensee), "supplier" (the party providing them), or "mutual". Use "not_applicable" for other fields;
- referenced_document_type: when status is referenced, one of order, statement_of_work, quality_agreement, schedule_or_exhibit, other_agreement; otherwise "not_applicable";
- quote: a short verbatim quote (at most 40 words) from the document that supports the value, copied exactly.

Leave out fields the document does not address at all. A value the document does not support is worse than leaving the field out.

Also give:
- transaction_type: from the listed types, or "none_fit".
- changes: only if this document amends, restates, extends or replaces an earlier agreement between the parties. For each term it changes: the field name (or "other: <short term>" if no field fits); direction: increase, decrease, extend, shorten, add, remove, replace or clarify; change_category: commercial_expansion, price_change, relief_to_buyer, relief_to_supplier, or administrative; before (the earlier value if the document states it, else empty); after; and a short verbatim quote. Leave empty for an original agreement.

<schema>
{schema}
</schema>
