# Sources

What [/idea](README.md) builds on, what else was looked at, and the BibTeX. The two works whose material is in the code itself, El Agente Creativo and IDEAgent, are in [NOTICE](NOTICE) as well, with what was changed.

## What came from where

| Source | What this skill took from it |
|---|---|
| **IDEAgent**: Gumma, Majumder, Sinhahajari and Poria, 2026. [Paper](https://arxiv.org/abs/2607.22375), [code](https://github.com/declare-lab/IDEAgent) (MIT, as its `pyproject.toml` says; it has no licence file) | One of the three kinds of writer in deeper runs. Its whole search runs with its own code and prompts, unedited, at commit [86ff58f](https://github.com/declare-lab/IDEAgent/commit/86ff58ff9065600f4bd81eb415a1b3565130b11b); fresh Claude Code helpers answer its model calls. Three things are set differently: drafts that pass are not rewritten, three helpers instead of five judge whether a draft is sound, and the topic goes in as the first paper, because IDEAgent never shows a model the topic's name. Its code is not in this repository; only its settings are, changed as [NOTICE](NOTICE) says. |
| **El Agente Creativo**: Zhang, Gonthier, Nakaji, Zook, Aspuru-Guzik and Bernales, 2026. [Paper](https://arxiv.org/abs/2612.21016) (CC BY 4.0) | Giving every draft to a fresh writer with a direction of its own, and the request to that writer, adapted from the paper's Table 18. [NOTICE](NOTICE) says what was changed. |
| **IdeaSpark** in ResearchStudio-Idea: Zhao and others, 2026. [Paper](https://arxiv.org/abs/2607.04439) (CC BY 4.0), [code](https://github.com/microsoft/ResearchStudio) (MIT) | Two questions for the checkers, in our words. What is the obvious version of this idea, and why does it not settle the matter? There are [three honest answers](https://github.com/microsoft/ResearchStudio/blob/2606133/ResearchStudio-Idea/skills/idea_spark/references/design-notes.md): it rests on something false, it works and is known, or it works and nobody believes it. And does the prediction test more than what was changed? |
| **ARIS**: Yang, Li and Li, 2026. [Paper](https://arxiv.org/abs/2605.03042) (CC BY 4.0), [code](https://github.com/wanshuiyin/Auto-claude-code-research-in-sleep) (MIT) | The rule that "already answered" needs a named paper, from its [novelty check](https://github.com/wanshuiyin/Auto-claude-code-research-in-sleep/blob/d2d7484/skills/novelty-check/SKILL.md), in our words. |
| **ideate**, by Mads Thines, 2026. [Code](https://github.com/mthines/agent-skills/blob/a252d3c/skills/analysis/ideate/SKILL.md) (MIT) | Saying what holds a weaker idea back, and naming one bold pick. |
| **AI Research Preference Models**: Foster and others, 2026. [Paper](https://arxiv.org/abs/2608.13940) | Why every survivor gets a short test before anybody ranks it: trials of five minutes picked the better of two machine-learning programs 79% of the time with a large graphics card and about 73% on the processor alone, as here (read off its Figure 11); single models that only read, 65 to 67%. |
| **Ideation Arena**: Chen and others, 2026. [Paper](https://arxiv.org/abs/2608.29696) | Why drafts from a plain prompt go in among the others: in a blind vote by 105 researchers, some agent systems did worse than the plain model. |
| **Aggregate vs. Personalized Judges**: Hirota and others, 2026. [Paper](https://arxiv.org/abs/2604.22517) | Why the skill remembers which ideas you kept or dropped, and why: judges that had seen a person's earlier scores agreed with that person better. |
| **The Ideation-Execution Gap**: Si, Hashimoto and Yang, 2025. [Paper](https://arxiv.org/abs/2506.20803) | Why the report warns that a score on paper is no forecast. |
| **Second Opinions or Echoes?**: Wei and others, 2026. [Paper](https://arxiv.org/abs/2612.05742) | Why the report does not count its three scorers as three opinions, and why no other model families were added. |

The scoring criteria, the order of the steps, all other requests to helpers and the scripts were written for this project.

## Services it asks

The scripts look up the titles and abstracts of cited papers. They send paper IDs and nothing else.

- [arXiv](https://info.arxiv.org/help/api/index.html). Thank you to arXiv for use of its open access interoperability.
- [OpenAlex](https://openalex.org) (Priem, Piwowar and Orr, 2022).
- [Semantic Scholar](https://www.semanticscholar.org/product/api) (Kinney and others, 2023; second version 2025).
- The helpers search with [alphaXiv](https://www.alphaxiv.org) if you have connected it, and with Claude Code's web search.

## Looked at, but not used

| Source | What it does | Why not |
|---|---|---|
| [AI-Researcher](https://github.com/HKUDS/AI-Researcher) (Tang and others, 2025, [paper](https://arxiv.org/abs/2505.18705)) | carries research through from idea to paper | not tried yet; in Ideation Arena it was the only one of five agent systems that beat the plain model on both base models |
| [AI-Researcher](https://github.com/NoviScl/AI-Researcher) (Si, Yang and Hashimoto, 2024, [paper](https://arxiv.org/abs/2409.04109)) | searches, writes many ideas, removes repeats, ranks and filters | its first step, thousands of short ideas, was more than wanted here |
| [IdeaScientist](https://github.com/jiarui-liu/IdeaScientist) (Liu and others, 2026, [paper](https://arxiv.org/abs/2610.04074)) | looks for a mechanism in another field that solved a similar problem | a trained system of its own; its code may not be used commercially |
| [Abelio](https://arxiv.org/abs/2611.22988) (Nah and others, 2026) | restates the goal in other terms before it searches | not tried yet; its authors tested it in cell biology |
| [InsightPro](https://github.com/Einsia/InsightPro) (Liu and others, 2026, [paper](https://arxiv.org/abs/2611.40962)) | a library of insights condensed from papers | its own library and service; the repository states no licence |
| [Co-Scientist](https://arxiv.org/abs/2502.18864) (Gottweis and others, 2025) | ideas compete in a tournament | the full code is not public |
| [BVSR](https://arxiv.org/abs/2611.12184) (Xu and others, 2026) | writes from little information about the task, selects with what earlier tries showed | needs earlier results on the same task |
| [BoLeBench](https://arxiv.org/abs/2612.35887) (Yang and others, 2026) | tests how well models pick the better research attempt | counting wins between pairs picked the best attempt 2.8 points more often, too little for its price here |
| [Idea diversity in LLMs](https://arxiv.org/abs/2602.20408) (Deng, Brucks and Toubia, 2026) | has the model think as different ordinary people | writers get different starting points instead |
| [ce-ideate](https://github.com/EveryInc/compound-engineering-plugin/tree/main/skills/ce-ideate), [ADHD](https://github.com/UditAkhourii/adhd), [cc-tree](https://github.com/skymanbp/cc-tree), [av/skills ideate](https://github.com/av/skills/tree/master/ideate) (all MIT) | skills that find ideas on any subject | general; this one is for research questions, with their literature |

## BibTeX

For the papers used and quoted.

```bibtex
@misc{gumma2026ideagentagenticqualitydiversitysearch,
      title={IDEAgent: Agentic Quality-Diversity Search for Research Idea Generation},
      author={Varun Gumma and Navonil Majumder and Soumitra Sinhahajari and Soujanya Poria},
      year={2026},
      eprint={2607.22375},
      archivePrefix={arXiv},
      primaryClass={cs.AI},
      url={https://arxiv.org/abs/2607.22375}
}

@misc{zhang2026elagentecreativoways,
      title={El Agente Creativo: The Many Ways an Idea Begins},
      author={Zijian Zhang and Jérôme F. Gonthier and Kouhei Nakaji and Alex Zook and Alán Aspuru-Guzik and Varinia Bernales},
      year={2026},
      eprint={2612.21016},
      archivePrefix={arXiv},
      primaryClass={cs.AI},
      url={https://arxiv.org/abs/2612.21016}
}

@misc{zhao2026researchstudioideaevidencegroundedresearchideationskill,
      title={ResearchStudio-Idea: An Evidence-Grounded Research-Ideation Skill Suite from ML Conference Outcomes},
      author={Qihao Zhao and Yangyu Huang and Yalun Dai and Lingao Xiao and Jianjun Gao and Xin Zhang and Wenshan Wu and Scarlett Li and Yang He and Yan Lu and Yap Kim Hui},
      year={2026},
      eprint={2607.04439},
      archivePrefix={arXiv},
      primaryClass={cs.AI},
      url={https://arxiv.org/abs/2607.04439}
}

@misc{yang2026arisautonomousresearchadversarial,
      title={ARIS: Autonomous Research via Adversarial Multi-Agent Collaboration},
      author={Ruofeng Yang and Yongcan Li and Shuai Li},
      year={2026},
      eprint={2605.03042},
      archivePrefix={arXiv},
      primaryClass={cs.SE},
      url={https://arxiv.org/abs/2605.03042}
}

@misc{foster2026airesearchpreferencemodels,
      title={AI Research Preference Models},
      author={Thomas Simon Foster and Bassel Al Omari and Tingchen Fu and Thomas Mann and Carl Domond and Lucia Cipolina-Kun and Bhavul Gauri and Muna Aghamelu and Alexander D. Goldie and Eryk Helenowski and Jean-Christophe Gagnon-Audet and Alberto Pepe and Saba Nazir and Daniel Izcovich and Noam Levi and Rishi Hazra and Karen Hambardzumyan and Nicolas Baldwin and Xian Li and Martin Josifoski and Paris Giampouras and Masoud Jalili Sabet and Anya Sims and Hela Momand and Tatiana Shavrina and Despoina Magka and Jason Weston and Yulin Wang and Anirudh Goyal and João Henriques and Yoram Bachrach and Emily McMilin and Jakob Nicolaus Foerster},
      year={2026},
      eprint={2608.13940},
      archivePrefix={arXiv},
      primaryClass={cs.AI},
      url={https://arxiv.org/abs/2608.13940}
}

@misc{chen2026ideationarenaevaluatingllm,
      title={Ideation Arena: Evaluating LLM Generated Research Ideas with Battle-style Human Expert Assessment},
      author={Zhiyu Chen and Keyu Zhao and Jigao Fu and Dong Liang and Yanbiao Wu and Jiaoyang Li and Haidong Xue and Xinhua Zeng and Yuanyi Zhen and Fengli Xu and Yong Li},
      year={2026},
      eprint={2608.29696},
      archivePrefix={arXiv},
      primaryClass={cs.AI},
      url={https://arxiv.org/abs/2608.29696}
}

@misc{hirota2026aggregatevspersonalizedjudges,
      title={Aggregate vs. Personalized Judges in Business Idea Evaluation: Evidence from Expert Disagreement},
      author={Wataru Hirota and Tomoki Taniguchi and Tomoko Ohkuma and Kosuke Takahashi and Takahiro Omi and Kosuke Arima and Takuto Asakura and Chung-Chi Chen and Tatsuya Ishigaki},
      year={2026},
      eprint={2604.22517},
      archivePrefix={arXiv},
      primaryClass={cs.CL},
      url={https://arxiv.org/abs/2604.22517}
}

@misc{si2025ideationexecutiongapexecutionoutcomes,
      title={The Ideation-Execution Gap: Execution Outcomes of LLM-Generated versus Human Research Ideas},
      author={Chenglei Si and Tatsunori Hashimoto and Diyi Yang},
      year={2025},
      eprint={2506.20803},
      archivePrefix={arXiv},
      primaryClass={cs.CL},
      url={https://arxiv.org/abs/2506.20803}
}

@misc{wei2026secondopinionsechoesmeasuring,
      title={Second Opinions or Echoes? Measuring Shared Errors Across LLM Peer Review Stages},
      author={Yuxiang Wei and Sherry Ruan and Liwei Jiang and Qizhen Lan and Jonas Mueller},
      year={2026},
      eprint={2612.05742},
      archivePrefix={arXiv},
      primaryClass={cs.CL},
      url={https://arxiv.org/abs/2612.05742}
}

@misc{sternlicht2026oldideasnovelproblems,
      title={Old Ideas, Novel Problems: The Instability of LLM-Based Novelty Evaluation},
      author={Noy Sternlicht and Simra Shahid and Peter Jansen and Daniel S. Weld and Pao Siangliulue and Tom Hope},
      year={2026},
      eprint={2610.02022},
      archivePrefix={arXiv},
      primaryClass={cs.CL},
      url={https://arxiv.org/abs/2610.02022}
}

@misc{priem2022openalexfullyopenindexscholarly,
      title={OpenAlex: A fully-open index of scholarly works, authors, venues, institutions, and concepts},
      author={Jason Priem and Heather Piwowar and Richard Orr},
      year={2022},
      eprint={2205.01833},
      archivePrefix={arXiv},
      primaryClass={cs.DL},
      url={https://arxiv.org/abs/2205.01833}
}

@misc{kinney2025semanticscholaropendata,
      title={The Semantic Scholar Open Data Platform},
      author={Rodney Kinney and Chloe Anastasiades and Russell Authur and Iz Beltagy and Jonathan Bragg and Alexandra Buraczynski and Isabel Cachola and Stefan Candra and Yoganand Chandrasekhar and Arman Cohan and Miles Crawford and Doug Downey and Jason Dunkelberger and Oren Etzioni and Rob Evans and Sergey Feldman and Joseph Gorney and David Graham and Fangzhou Hu and Regan Huff and Daniel King and Sebastian Kohlmeier and Bailey Kuehl and Michael Langan and Daniel Lin and Haokun Liu and Kyle Lo and Jaron Lochner and Kelsey MacMillan and Tyler Murray and Chris Newell and Smita Rao and Shaurya Rohatgi and Paul Sayre and Zejiang Shen and Amanpreet Singh and Luca Soldaini and Shivashankar Subramanian and Amber Tanaka and Alex D. Wade and Linda Wagner and Lucy Lu Wang and Chris Wilhelm and Caroline Wu and Jiangjiang Yang and Angele Zamarron and Madeleine Van Zuylen and Daniel S. Weld},
      year={2025},
      eprint={2301.10140},
      archivePrefix={arXiv},
      primaryClass={cs.DL},
      url={https://arxiv.org/abs/2301.10140}
}
```
