# Grounding and Hallucination

## What hallucination is

Hallucination is the production of confident, fluent, plausible output that is factually wrong or unsupported by any source. It is not a malfunction to be patched but a direct consequence of how language models work: a model trained to predict likely continuations of text will produce the most plausible-sounding continuation whether or not it is true. Fluency and accuracy are separate properties, and models optimise strongly for the former.

Several situations reliably provoke hallucination. Questions about specific facts the model was never trained on, such as a particular institution's syllabus, invite fabrication because a plausible answer exists even though the true one is unknown. Questions about events after the training cut-off produce confident but outdated answers. Requests for citations are especially dangerous, because reference formats are highly patterned and a model can generate a perfectly formatted citation to a paper that does not exist.

## Grounding as the primary defence

Grounding means constraining a model to answer from supplied evidence rather than from memory. The mechanism has two parts: retrieving relevant source text and placing it in the prompt, and instructing the model explicitly to answer only from that text and to say when the text is insufficient. Both parts are necessary — supplying passages without instructing the model to rely on them leaves it free to blend memory with evidence.

Grounding reduces hallucination substantially but does not eliminate it. A model can still misread a passage, combine two passages into an unsupported conclusion, or fill a gap in the evidence with a plausible invention while appearing to cite the passage. Grounding therefore lowers the probability of fabrication and, more importantly, makes fabrication *detectable*, because a claim can be checked against a passage the user can read.

## The insufficient-context problem

The hardest instruction to enforce is "say so when the context does not contain the answer". Models are strongly biased toward being helpful and will often produce an answer anyway, drawing on general knowledge while giving the impression it came from the supplied documents. This produces the worst outcome in a RAG system: an ungrounded claim wearing the appearance of a grounded one.

Two mitigations are effective. The first is to make the fallback an explicit, legitimate branch of the system rather than a failure, so the model is offered a sanctioned way to say the documents do not cover this. The second is to label the answer's provenance in the interface, so the user sees whether an answer was grounded in retrieved passages or drawn from general knowledge. This project does both: relevance grading decides which branch runs, and the answer is visibly marked as grounded or general.

## Faithfulness versus relevance

Two distinct properties must hold for a grounded answer to be trustworthy. Faithfulness means every claim in the answer is supported by the retrieved passages. Relevance means the answer actually addresses the question asked. These fail independently: a system can produce a perfectly faithful summary of retrieved passages that does not answer the question, or a directly responsive answer containing claims found nowhere in the passages.

Faithfulness is assessed by decomposing an answer into individual claims and checking each against the supplied context, a procedure that can itself be automated with an LLM judge. Relevance is assessed by asking whether the answer addresses the user's actual information need. Reporting both separately is necessary because the remedies differ: unfaithfulness calls for stronger prompt constraints, while irrelevance usually indicates a retrieval or query-rewriting problem.

## Citation and verifiability

Showing which passages produced an answer converts an unverifiable assertion into a checkable one, and is the most valuable single feature of a grounded system in an educational setting. A student who can see the source passage can confirm the answer, notice a misreading, and learn where in their own notes the material appears. This project displays each retrieved passage with its filename, folder, and similarity score for exactly this reason.

Citations must be generated from the retrieval system rather than requested from the model. A model asked to cite its sources will produce plausible-looking references that may not correspond to anything retrieved, since generating a convincing citation is a pattern-completion task the model performs well regardless of truth. Citations attached programmatically from the actual retrieved chunks cannot be fabricated.

## Practical checklist for reducing hallucination

Retrieve relevant evidence and place it in the prompt. Instruct the model explicitly to answer only from that evidence. Grade retrieved passages for relevance and discard those that fail, so the model is not handed noise. Provide a sanctioned fallback branch for questions the corpus does not cover, and label its output as ungrounded. Attach citations programmatically from the retrieval layer rather than asking the model for them. Display passages to the user so claims can be checked. Prefer a lower temperature for factual tasks, since higher temperature increases the variety of plausible inventions.

## Exam-style questions

**Q: Why is hallucination described as inherent rather than as a bug?**
A: Because a language model is trained to predict plausible continuations of text, and plausibility is independent of truth. Fluency and accuracy are separate properties, and the training objective optimises strongly for fluency, so confident wrong output is an expected consequence of the mechanism rather than a defect in it.

**Q: Grounding does not eliminate hallucination. What does it actually achieve?**
A: It substantially lowers the probability of fabrication and, more importantly, makes fabrication detectable, because every claim can be checked against a passage the user can read. Misreading a passage or combining passages into an unsupported conclusion remains possible.

**Q: Describe the insufficient-context problem and two mitigations.**
A: Models biased toward helpfulness will answer even when the retrieved context lacks the answer, drawing on general knowledge while appearing to cite the documents — an ungrounded claim disguised as a grounded one. Mitigations are making the general-knowledge fallback an explicit sanctioned branch rather than a failure, and labelling the answer's provenance in the interface.

**Q: Distinguish faithfulness from answer relevance.**
A: Faithfulness means every claim in the answer is supported by the retrieved passages; relevance means the answer addresses the question asked. They fail independently, and the remedies differ: unfaithfulness calls for stronger prompt constraints, whereas irrelevance usually points to a retrieval or query-rewriting failure.

**Q: Why must citations be attached programmatically rather than requested from the model?**
A: Because producing a convincing citation is a pattern-completion task a model performs well regardless of truth, so a model asked to cite will invent plausible references. Citations attached from the actual retrieved chunks by the retrieval layer cannot be fabricated.
