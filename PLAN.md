# Plan de projet : plateforme d'apprentissage sur Apertus (challenge Public AI)

> Soumission : **samedi 5 décembre, 14:00** (repo par mail à jury@swiss-ai-weeks.ch)
> Pitch : 3 min + 2 min de Q&A. Le jury juge **la valeur publique, pas le polish**.

---

## 1. Positionnement : pourquoi seule une IA publique le permet

La question du jury sera : *« What would you never build on a private API? »*. Notre réponse tient en trois piliers, qui reprennent les trois directions du challenge :

| Pilier | Ce qu'on construit | Pourquoi pas sur une API privée |
|---|---|---|
| **Serve the public** | App pour écoles, multilingue FR/DE/IT (+ romanche ou suisse allemand en bonus) | Les données de mineurs restent en Suisse, conditions stables, aucune licence par élève |
| **Missing layer** | Pseudonymisation des élèves avant tout appel au LLM, rien de sensible stocké chez le fournisseur | Une école peut l'auditer : le code et le modèle sont ouverts |
| **Improve the utility** | Les profs valident ou corrigent les sorties du LLM, ce qui produit un **dataset ouvert reversé à Apertus** | Sur une API privée, ce serait du travail gratuit pour une entreprise. Ici, ça enrichit un bien commun |

Prix bonus **« Best use of Apertus »** : afficher l'ID du modèle dans l'UI, comparer Apertus à un autre modèle sur nos tâches, documenter **une chose qu'il fait moins bien** et la remonter aux développeurs.

---

## 2. Suggestions sur votre vision

1. **Définir le format d'exercice JSON en premier.** C'est le contrat entre le front, le back, le LLM et les profs. Tout le reste en dépend (section 4).
2. **Exercices paramétriques : le LLM écrit le template, le code calcule la réponse.** Ne jamais faire confiance au LLM pour la bonne réponse d'un exercice de calcul. Le template contient des variables (`a`, `b`) et une expression de solution, évaluée côté serveur avec `sympy` ou `simpleeval`, jamais avec `eval`. On obtient des exercices infinis et toujours justes.
3. **Le tuteur ne donne pas la réponse.** Prompt système socratique : indices progressifs, renvoi au passage du document du prof avec citation. C'est l'argument pédagogique n°1 face au « ChatGPT fait les devoirs ».
4. **Taguer chaque exercice par compétence** (`skill: "fractions.addition"`). Sans tags, les statistiques et la remédiation sont impossibles. C'est la clé des lacunes.
5. **RAG simple : BM25 plutôt que des embeddings.** Les documents d'un prof sont petits. `rank_bm25` + découpage par paragraphes suffit, sans dépendre d'un endpoint d'embeddings qu'on ne connaît pas. Chaque chunk a un ID, ce qui permet au LLM de citer `[doc:3 §2]` et au front d'afficher la source cliquable.
6. **Exercices interactifs : un catalogue fermé de 2-3 widgets** paramétrables par le prof, par exemple un curseur qui modifie un graphe de fonction, une droite numérique, des barres de fractions. Un « Brilliant générique » est irréalisable en 24 h. Trois widgets bien animés suffisent pour impressionner.
7. **Profondeur agentique (critère du jury) :** un pipeline d'agents visible plutôt qu'un simple chat (section 5).
8. **Données de démo pré-remplies :** une classe fictive de 20 élèves avec des réponses réalistes et des lacunes marquées. Sinon les stats sont vides pendant la démo.
9. **Auth minimale :** email + mot de passe haché avec argon2, cookie de session httpOnly, rôle prof/élève. Les élèves rejoignent une classe avec un **code de classe**. Pas de reset de mot de passe ni de vérification d'email : ça ne rapporte aucun point.
10. **Plan B réseau :** cacher les réponses LLM du scénario de démo. Si l'API est lente ou en panne pendant le jugement, la démo passe quand même.

---

## 3. Stack technique recommandée

| Couche | Choix | Raison |
|---|---|---|
| Backend | **Python + FastAPI** + SQLModel | Rapide à écrire, validation Pydantic des sorties JSON du LLM |
| BDD | **SQLite** | Zéro config, un fichier, reproductible pour le jury |
| Auth | `argon2-cffi` + sessions en cookie | Simple et sûr |
| LLM | Client OpenAI-compatible vers `platform.publicai.co` | `swiss-ai/apertus-v1.5-70b` (génération, diagnostic) et `-8b` (chat rapide), à mesurer |
| RAG | `rank_bm25` + extraction PDF/MD (`markitdown`) | Pas d'infra vectorielle |
| Calcul | `sympy` / `simpleeval` | Réponses justes garanties |
| Frontend | **React + Vite + TypeScript + Tailwind** | Écosystème connu |
| Animations | **Motion** (ex-Framer Motion) | Transitions fluides à moindre effort |
| Graphes | `recharts` (stats) + `mafs` ou `function-plot` (widgets maths) | Interactifs prêts à l'emploi |
| i18n | `i18next` | UI FR/DE/IT |

Lancement en une commande (`docker compose up` ou `make dev`) pour le critère « reproductible ».

---

## 4. Format d'exercice (JSON) : à figer dès le début

```json
{
  "id": "frac-add-01",
  "version": 1,
  "skill": "fractions.addition",
  "difficulty": 2,
  "language": "fr",
  "type": "numeric",
  "prompt": "Calcule {a}/{b} + {c}/{d}. Donne le résultat en décimal.",
  "params": {
    "a": { "int": [1, 9] }, "b": { "int": [2, 9] },
    "c": { "int": [1, 9] }, "d": { "int": [2, 9] }
  },
  "solution": { "expr": "a/b + c/d", "tolerance": 0.01 },
  "hints": [
    "Pour additionner deux fractions, il faut un dénominateur commun.",
    "Le dénominateur commun peut être {b}·{d}."
  ],
  "explanation": "On met au même dénominateur puis on additionne les numérateurs.",
  "widget": { "kind": "fraction-bars", "bind": ["a", "b", "c", "d"] },
  "source_refs": ["doc:3"]
}
```

Types à supporter :
- `mcq` : choix multiple. Chaque mauvaise option est taguée par l'erreur typique qu'elle révèle, utile pour le diagnostic.
- `numeric` : réponse numérique avec tolérance.
- `short_text` : réponse courte corrigée par le LLM avec une **grille fournie par le prof**.
- `widget` optionnel sur chaque type.

Validation : schéma Pydantic côté back. Toute sortie LLM invalide est relancée avec le message d'erreur (2 essais max).

---

## 5. Agents (pipeline Apertus)

```
Prof : documents + objectifs
        │
        ▼
[Agent Générateur] ──► templates JSON ──► [Agent Vérificateur] ──► validation prof ──► séance
                                            (instancie, calcule la solution,
                                             teste la cohérence, rejette sinon)

Élève : répond
        │
        ├──► [Agent Tuteur] (chat) : indices socratiques + citations des docs du prof (RAG)
        │
        └──► tentatives ──► [Agent Diagnostic] ──► compétences faibles + erreurs typiques
                                     │
                                     ▼
                           [Agent Remédiation] ──► rappel théorique ciblé (cité)
                                                  + nouveau lot d'exercices sur les lacunes

Prof : tableau de bord ◄── stats agrégées + synthèse rédigée par le LLM
       (« 60 % de la classe confond numérateur et dénominateur »)
```

**Couche de confidentialité, avant chaque appel :** les noms sont remplacés par `Élève_7`, les emails et numéros sont retirés. On l'affiche dans l'UI : « ce qui part au modèle ».

**Boucle d'amélioration :** 👍/👎 et correction du prof sur chaque exercice généré et chaque réponse du tuteur. Ces retours sont stockés dans une table `feedback`. Bouton **« Exporter le dataset ouvert »** (JSONL, anonymisé).

---

## 6. Modèle de données

```
users          (id, email, password_hash, role[teacher|student], display_name, lang)
classes        (id, teacher_id, name, join_code)
class_members  (class_id, student_id)
documents      (id, class_id, title, filename, created_at)
doc_chunks     (id, document_id, idx, text)
sessions       (id, class_id, title, language, published)
exercises      (id, session_id, template_json, skill, difficulty, origin[teacher|llm], validated)
attempts       (id, student_id, exercise_id, params_json, answer, correct, hints_used, duration_s, created_at)
chat_messages  (id, student_id, exercise_id, role, content, cited_chunks, created_at)
feedback       (id, teacher_id, target_type, target_id, rating, correction, created_at)
```

---

## 7. API (backend)

| Méthode | Route | Rôle |
|---|---|---|
| POST | `/auth/register`, `/auth/login`, `/auth/logout` | tous |
| GET | `/me` | tous |
| POST | `/classes`, GET `/classes/:id` | prof |
| POST | `/classes/join` (code) | élève |
| POST | `/classes/:id/documents` (upload) | prof |
| POST | `/sessions`, PUT `/sessions/:id` | prof |
| POST | `/sessions/:id/exercises` (JSON fourni) | prof |
| POST | `/sessions/:id/generate` (agent générateur) | prof |
| GET | `/sessions/:id/next` (exercice instancié) | élève |
| POST | `/attempts` | élève |
| POST | `/tutor/chat` (streaming SSE) | élève |
| GET | `/students/me/remediation` | élève |
| GET | `/classes/:id/stats` | prof |
| POST | `/feedback`, GET `/export/dataset.jsonl` | prof |

---

## 8. Frontend : écrans

**Prof**
1. Tableau de bord classe : heatmap élèves × compétences, top 3 des lacunes avec synthèse LLM.
2. Éditeur de séance : ajout manuel, import JSON ou bouton « Générer avec Apertus », aperçu live de l'exercice.
3. Documents : upload et liste.
4. Revue : 👍/👎 sur les contenus générés, export du dataset.

**Élève**
1. Mes séances.
2. Écran d'exercice, inspiré de Brilliant : une question à la fois, widget interactif, retour animé (correct ✓ / incorrect avec explication), chat tuteur en panneau latéral, documents consultables.
3. « Mon parcours » : compétences maîtrisées ou à revoir, bouton « Réviser mes lacunes » qui affiche le rappel théorique puis le nouveau lot d'exercices.

**Design :** épuré, une couleur d'accent, beaucoup d'espace. Transitions Motion entre questions, micro-animations sur les réponses, barre de progression animée. Badge discret « Propulsé par Apertus · swiss-ai/apertus-v1.5-70b · données en Suisse ».

---

## 9. MVP et priorités

**P0, indispensable pour la démo**
- [ ] Auth prof/élève + classe avec code
- [ ] Format JSON + import + rendu des types `mcq` et `numeric`
- [ ] Génération d'exercices par Apertus + vérificateur
- [ ] Chat tuteur avec RAG et citations
- [ ] Enregistrement des tentatives + stats par compétence pour le prof
- [ ] Remédiation : rappel théorique et nouveau lot ciblé
- [ ] Données de démo pré-remplies

**P1, ce qui fait gagner**
- [ ] Couche de pseudonymisation visible
- [ ] Feedback prof + export du dataset ouvert
- [ ] 2 widgets interactifs animés
- [ ] Multilingue : un élève germanophone avec des docs du prof en français
- [ ] Mini-benchmark Apertus vs un autre modèle + « ce qu'il fait moins bien »

**P2, si le temps le permet**
- [ ] Type `short_text` corrigé par grille
- [ ] Romanche ou suisse allemand
- [ ] Widget supplémentaire

---

## 10. Planning (≈ 24 h de travail effectif)

| Créneau | Objectif |
|---|---|
| **Ven 14:00–15:30** | Repo, squelette back+front, **test de la clé API et mesure de latence 8b vs 70b**, schéma JSON figé |
| **Ven 15:30–19:00** | Auth + classes, import et rendu des exercices, RAG + chat tuteur |
| **Ven 19:00–22:00** | Agent générateur + vérificateur, tentatives + stats brutes |
| **Sam 07:00–10:00** | Diagnostic + remédiation, tableau de bord prof, pseudonymisation |
| **Sam 10:00–12:00** | Widgets, animations, feedback et export, données de démo, benchmark Apertus |
| **Sam 12:00–13:30** | **Gel des features.** README, réponses LLM du scénario en cache, répétition du pitch |
| **Sam 13:30–14:00** | Soumission |

Répartition suggérée (4 personnes) :
- **A :** backend, auth et données.
- **B :** agents LLM, prompts et RAG.
- **C :** frontend élève et widgets.
- **D :** frontend prof, stats et pitch.

---

## 11. Scénario de démo (3 min)

1. **Le problème (20 s).** Les écoles veulent de l'IA, mais ne peuvent pas envoyer les données d'élèves mineurs à un fournisseur privé dont les conditions changent.
2. **Le prof (40 s).** Il dépose son cours sur les fractions, clique sur « Générer », valide les exercices et voit l'agent vérificateur en action.
3. **L'élève (60 s).** Il fait une erreur, demande de l'aide au tuteur en allemand, reçoit un indice (pas la réponse) avec une citation du cours en français, puis obtient un lot de remédiation.
4. **Le prof (30 s).** La heatmap montre que 60 % de la classe confond les dénominateurs, avec la synthèse générée.
5. **Pourquoi public (30 s).** Pseudonymisation visible, données en Suisse, feedback des profs reversé en dataset ouvert à Apertus : *« Sur une API privée, ce travail enrichirait une entreprise. Ici, il améliore un bien commun. »*

---

## 12. Risques

| Risque | Parade |
|---|---|
| API lente ou indisponible | Cache des réponses de démo, 8b pour le chat |
| JSON invalide du LLM | Validation Pydantic + retry avec l'erreur |
| Réponses fausses du LLM | Solutions calculées par le code, jamais par le LLM |
| Périmètre trop large | Gel des features samedi à 12:00, P2 sacrifiable |
| Stats vides en démo | Script de seed |
