"""SAT Math templates: data, percentages and probability. Where the ACT asks the same thing, the idea is registered for both."""
from __future__ import annotations

from fractions import Fraction as F
from functools import partial

from smudge.quant.kit import Q, dec, fr, lin, m, num, only, pct, template, usd

sat, act = partial(template, "sat"), partial(template, "act")
DATA = "math.problem_solving_data"
WHOLE = lambda v: F(v).denominator == 1  # noqa: E731
_frac = lambda a, b: f"${fr(a, b)}$"  # noqa: E731


# ---- evaluating statistical claims ----
@sat(f"{DATA}.statistical_claims", 2, "a random sample speaks for the group it was drawn from")
def who_it_speaks_for(r):
    n = r.randrange(120, 620, 20)
    who, frame, q, key, wide, other = r.choice([
        ("A librarian", "all members of the Elm City Library who borrowed an e-book last year", "how easy the e-book app is to use", "All members of the Elm City Library who borrowed an e-book last year", "All members of the Elm City Library", "All people in the country who borrowed an e-book last year"),
        ("A park ranger", "all visitors who camped in Cedar State Park last summer", "whether the campsites were clean", "All visitors who camped in Cedar State Park last summer", "All visitors to Cedar State Park last summer", "All people who camped in any state park last summer"),
        ("A college dean", "all second-year students at Harlow College", "how many hours they study each week", "All second-year students at Harlow College", "All students at Harlow College", "All second-year college students in the country"),
        ("The manager of a theater", "all people who bought a ticket to a matinee at the theater this season", "how they heard about the show", "All people who bought a ticket to a matinee at the theater this season", "All people who bought any ticket at the theater this season", "All people who live in the same city as the theater"),
        ("A farm adviser", "all apple growers in Wexford County", "how much water they used last July", "All apple growers in Wexford County", "All farmers in Wexford County", "All apple growers in the state")])
    return Q(f"{who} selected {n} people at random from {frame} and asked each of them {q}. What is the largest group to which the results of this survey can be generalized?", key, frame[0].upper() + frame[1:],
             wrong=[(wide, "This group includes people who had no chance of being selected."), (other, "This group reaches past the list the sample was drawn from."), (f"Only the {n} people who were asked", "A random sample does support a statement about the whole group it was drawn from.")],
             step="Results from a random sample apply to the group the sample was selected from, and to no larger group.", trap="The larger group sounds more useful, but some of its members could never have been selected.",
             full=f"Everyone selected came from {frame}. Because the selection was random, the results can be generalized to that whole group, but not beyond it.", how="Matched the answer to the group named in the question as the source of the sample.")


@sat(f"{DATA}.statistical_claims", 3, "a study that only observes cannot show a cause")
def a_link_is_not_a_cause(r):
    n = r.randrange(300, 1300, 50)
    pop, habit, less, link, cause = r.choice([
        ("adults in one large city", "how often they walk to work and how well they sleep", "People who walked to work more often reported better sleep", "walking to work more often is associated with better sleep", "Walking to work more often causes better sleep"),
        ("high school students in one state", "whether they play in a school band and what their grades are", "Students who play in a band had a higher mean grade", "playing in a school band is associated with higher grades", "Playing in a school band causes higher grades"),
        ("workers at one large company", "how many cups of coffee they drink a day and how stressed they feel", "Workers who drank more coffee reported more stress", "drinking more coffee is associated with feeling more stress", "Drinking more coffee causes more stress"),
        ("homeowners in one county", "whether they have a garden and how many of their neighbors they know", "Homeowners with a garden knew more of their neighbors", "having a garden is associated with knowing more neighbors", "Having a garden causes homeowners to know more neighbors")])
    key = f"Among {pop.replace(' one ', ' the ')}, {link}, but the study does not show that one causes the other."
    good = [x for x, sampled, assigned in ((key, True, False),) if sampled and not assigned]
    return Q(f"Researchers selected {n:,} {pop} at random and recorded {habit}. {less}. Which conclusion is best supported by this study?", key, only(good),
             wrong=[(f"{cause}, and this holds for all {pop.replace(' one ', ' the ')}.", "Nobody was assigned to do one thing or the other, so another difference between the groups could explain the result."), (f"The link was found only among the {n:,} people studied, so it says nothing about anyone else.", "The people were selected at random, so the link can be generalized to the group they came from."), ("No conclusion can be drawn, because the researchers did not study every person in the group.", "No study needs to reach everyone. A random sample is enough.")],
             step="Random selection lets the result speak for the group, but without random assignment there is no claim about cause.", trap="An association found in a survey is not evidence that one thing causes the other.",
             full="The researchers only recorded what people already did. People who chose differently may differ in many other ways, so the study supports an association. Because the sample was random, the association can be generalized to the group.", how="Checked the design: random selection, yes; random assignment, no.")


@sat(f"{DATA}.statistical_claims", 3, "random assignment supports a claim about cause")
def what_an_experiment_shows(r):
    n, wk = r.randrange(60, 260, 20), r.choice([4, 6, 8, 10, 12])
    vol, a, b, better, everyone = r.choice([
        ("adults who answered an advertisement", "take a 20-minute walk each day", "keep their usual routine", "a greater drop in resting heart rate", "adults"),
        ("students who signed up at one school", "review vocabulary with flash cards each day", "review by rereading a list each day", "greater gains on a vocabulary test", "students"),
        ("gardeners who asked to take part", "water their tomato plants in the morning", "water their tomato plants at noon", "a greater average yield", "gardeners"),
        ("runners who joined through a local club", "stretch for 10 minutes after each run", "do no stretching after a run", "a lower mean soreness rating", "runners")])
    key = f"The difference in routine likely caused the difference in results for these volunteers, but the result may not hold for all {everyone}."
    facts = {"assigned at random": True, "chosen at random": False}
    return Q(f"A study included {n} volunteers, all of them {vol}. Half of them were assigned at random to {a}, and the other half were assigned to {b}. After {wk} weeks, the first group had {better} than the second group, and the difference was statistically significant. Which conclusion is best supported?", key, key if facts["assigned at random"] and not facts["chosen at random"] else None,
             wrong=[(f"The difference in routine would cause the same results for all {everyone}.", "The volunteers were not a random sample, so the result cannot be stretched to everyone."), ("The routine and the results are associated, but nothing can be said about cause.", "Random assignment is exactly what allows a claim about cause."), ("No conclusion can be drawn, because the people in the study were volunteers.", "Volunteers limit who the result applies to. They do not undo the experiment.")],
             step="Random assignment supports a claim about cause, and only random selection supports a claim about a larger group.", trap="Random assignment and random selection are two different things, and this study had only the first.",
             full="Assigning volunteers to the two groups at random makes the groups alike apart from the routine, so the routine is the likely cause of the difference. The volunteers were not selected at random from a larger group, so the study does not show the same would happen for everyone.", how="Checked the design: random assignment, yes; random selection, no.")


@sat(f"{DATA}.statistical_claims", 2, "choose a design that can show a cause")
def design_that_shows_cause(r):
    n = 2 * r.randrange(30, 130, 5)
    T = [("a new practice app", "improves scores on an algebra test", "students at a school", "use the app", "use the usual worksheets", "algebra scores of the two groups"),
         ("a standing desk", "reduces back pain", "employees at a company", "use a standing desk", "use a regular desk", "levels of back pain in the two groups"),
         ("listening to music", "improves memory for a list of words", "students in a psychology course", "study the list with music", "study the list in silence", "numbers of words remembered by the two groups"),
         ("a daily vitamin", "reduces the number of colds", "residents of a retirement community", "take the vitamin", "take a pill with no active ingredient", "numbers of colds in the two groups")]
    x, y, who, a, b, o = r.choice(T)
    they = who.split()[0]
    designs = [(f"Assign half of the {n} {they} at random to {a} and the other half to {b}, and then compare the {o}.", True, ""),
               (f"Let each of the {n} {they} decide whether to {a}, and then compare the {o}.", False, "People who choose for themselves may differ in other ways that affect the result."),
               (f"Ask the {n} {they} whether they believe that {x} {y}, and find the percent who say yes.", False, "This measures opinions, not the effect."),
               (f"Have all {n} {they} {a}, and then record the {o.split(' of the two')[0].split(' in the two')[0].split(' by the two')[0]}.", False, "With no second group, there is nothing to compare the result with.")]
    return Q(f"A researcher wants to find out whether {x} {y} for a group of {n} {who}. Which of the following study designs is most appropriate?", designs[0][0], only(t for t, ok, _ in designs if ok), wrong=[(t, w) for t, _, w in designs[1:]],
             step="To test for a cause, assign the treatment at random and compare with a group that did not get it.", trap="Letting people pick their own group brings back every other difference between them.",
             full="Random assignment makes the two groups alike, on average, in everything except the treatment. A difference at the end can then be credited to the treatment.", how="Checked each design for a second group and for random assignment.")


@sat(f"{DATA}.statistical_claims", 1, "spot a sample that was not random")
def sample_that_leans(r):
    N, n, p = r.randrange(30, 190, 10) * 1000, r.randrange(400, 900, 50), r.randrange(71, 93)
    all_, goal, spot, said = r.choice([
        ("adults in a city", "ride a bus at least once a week", "getting off buses at the central station", "ride a bus at least once a week"),
        ("adults in a county", "exercise regularly", "leaving a fitness center", "exercise regularly"),
        ("residents of a town", "read at least one book a month", "entering the public library", "read at least one book a month"),
        ("adults in a city", "support building a new soccer stadium", "arriving at a professional soccer match", "support the new stadium")])
    the = all_.replace(" a ", " the ")
    key = f"The people surveyed were not selected at random from all the {the}."
    return Q(f"To estimate the percentage of the {N:,} {all_} who {goal}, a worker surveyed {n} people who were {spot}. Of the people surveyed, {p}% said that they {said}. Which of the following is the best reason that {p}% is unlikely to be a good estimate for all the {the}?", key, key if spot else None,
             wrong=[(f"The number of people surveyed was too small for a group of {N:,}.", f"A random sample of {n} would be large enough. How the people were selected is the problem."), (f"The worker did not survey all {N:,} people.", "No sample includes everyone. A random sample can still give a good estimate."), (f"A result above 50% cannot be used to describe a larger group.", "Any percentage from a good sample can be used as an estimate.")],
             step="Ask who had a chance of being surveyed.", trap="A large sample does not fix a sample drawn from the wrong place.", full=f"People who were {spot} are more likely than others to say yes, so the result is probably too high. A good estimate needs people selected at random from all the {the}.", how="Compared the group surveyed with the group the estimate is about.")


# ---- inference ----
@sat(f"{DATA}.inference", 2, "a larger random sample gives a smaller margin of error")
def larger_sample_smaller_margin(r):
    k, e = r.choice([4, 5, 6, 8, 9, 10]), r.choice([5, 6, 7, 8])
    n = r.choice([80, 100, 120, 150])
    p = r.randrange(35, 65)
    thing, names = r.choice([("the percentage of voters in a county who support a park tax", ("Poll A", "Poll B")), ("the percentage of customers who would buy a product again", ("Survey A", "Survey B")), ("the percentage of trees in a forest that are infected", ("Sample A", "Sample B"))])
    key = f"{names[1]}, because its sample is larger."
    small, big = F(1, n), F(1, n * k)
    return Q(f"Two random samples were taken from the same population to estimate {thing}. {names[0]} used {n} selections and {names[1]} used {n * k:,}. The margin of error was calculated in the same way for both, and both gave an estimate of {p}%. Which one most likely has the smaller margin of error?", key, f"{names[1] if big < small else names[0]}, because its sample is larger.",
             wrong=[(f"{names[0]}, because its sample is smaller.", "A smaller random sample varies more, so its margin of error is larger."), ("Neither, because the two estimates are the same.", "The estimate and the margin of error are separate. Equal estimates can have different margins."), ("Neither, because both samples came from the same population.", "The size of the sample matters, even when the population is the same.")],
             step="For random samples from one population, more selections mean a smaller margin of error.", trap="The margin of error depends on the size of the sample, not on the estimate being the same.", full=f"A sample of {n * k:,} pins the percentage down more closely than a sample of {n}, so {names[1]} most likely has the smaller margin of error.", how="Compared the variances, which shrink as 1 over the sample size.")


@sat(f"{DATA}.inference", 3, "turn an interval of percentages into an interval of people")
def interval_as_a_count(r):
    N, p, e = r.randrange(20, 90, 5) * 100, r.randrange(20, 70), r.randrange(2, 6)
    lo, hi = F(N * (p - e), 100), F(N * (p + e), 100)
    who, does = r.choice([("students at a university", "have a part-time job"), ("households in a town", "have solar panels"), ("members of a cycling club", "own more than one bicycle")])
    inside = F(N * p, 100) + F(N * r.choice([-1, 1]) * (e - 1), 100)
    vals = [inside, lo - F(N * 2, 100), hi + F(N * 2, 100), F(N * e, 100), F(N * (100 - p), 100)]
    if not all(map(WHOLE, vals)) or any((p - e) * N <= 100 * v <= (p + e) * N for v in vals[1:]):
        return None
    return Q(f"Based on a random sample, it is estimated that {p}% of the {N:,} {who} {does}, with an associated margin of error of {e} percentage points. Based on this estimate, which of the following is a plausible value for the number of these {who.split()[0]} who {does}?", inside, only(v for v in vals if (p - e) * N <= 100 * v <= (p + e) * N),
             wrong=[(vals[1], f"This is {num(vals[1] * 100 / N)}% of them, which is below the interval."), (vals[2], f"This is {num(vals[2] * 100 / N)}% of them, which is above the interval."), (vals[3], "This is the margin of error turned into people, not the estimate."), (vals[4], f"This is {100 - p}%, the share who do not.") if not p - e <= 100 - p <= p + e else (None, "")],
             step=f"The plausible percentages run from {p - e}% to {p + e}%.", trap="The number does not have to match the estimate exactly. It has to fall inside the interval.", full=f"{p - e}% of {N:,} is {dec(lo)} and {p + e}% of {N:,} is {dec(hi)}. Only {dec(inside)} is between them.", how="Found both ends of the interval as counts, then tested each choice as a percentage.")


@sat(f"{DATA}.inference", 3, "check a claim against an interval")
def claim_against_the_interval(r):
    claim, unit, thing = r.choice([(500, "grams", "bags of rice"), (750, "milliliters", "bottles of juice"), (40, "hours", "rechargeable batteries"), (120, "minutes", "small candles")])
    e = r.choice([2, 3, 4, 5]) if claim > 100 else r.choice([1, 2])
    gap = r.choice([-1, 1]) * (e + r.randrange(1, 4))
    mean = claim + gap
    n = r.randrange(50, 200, 10)
    lo, hi = mean - e, mean + e
    verb = {"grams": "hold", "milliliters": "hold", "hours": "last", "minutes": "burn for"}[unit]
    key = f"The company's claim is not plausible, because {claim} is not between {lo} and {hi}."
    return Q(f"A company claims that its {thing} {verb} a mean of {claim} {unit}. In a random sample of {n}, the mean was {mean} {unit}, with an associated margin of error of {e} {unit if e > 1 else unit[:-1]}. Which of the following is the best conclusion about the mean for all of the company's {thing}?", key, key if not lo <= claim <= hi else None,
             wrong=[(f"The mean for all of them is exactly {mean} {unit}.", "A sample gives an estimate, not the exact mean."), (f"The company's claim is plausible, because {mean} is close to {claim}.", f"Close is not enough. The two are {abs(gap)} apart, which is more than the margin of {e}."), (f"Every one of them measures between {lo} and {hi} {unit}.", "The interval is about the mean, not about each item.")],
             step=f"The plausible values for the mean run from {lo} to {hi}.", trap="The interval describes the mean of all the items, not the size of any single one.", full=f"${mean} - {e} = {lo}$ and ${mean} + {e} = {hi}$. The claimed mean, {claim}, is outside that interval, so the claim is not plausible.", how="Built the interval, then tested whether it holds the claim.")


# ---- probability ----
@sat(f"{DATA}.probability", 1, "favorable outcomes over all outcomes")
def the_rest_of_the_bag(r):
    a, b, c_ = r.randrange(4, 15), r.randrange(4, 15), r.randrange(3, 15)
    tot = a + b + c_
    if len({a, b, c_}) < 3 or tot not in (20, 24, 25, 30, 32, 36, 40):
        return None
    thing, x, y, z = r.choice([("tiles", "red", "blue", "green"), ("tickets", "silver", "gold", "white"), ("pens", "black", "blue", "red")])
    bag = [x] * a + [y] * b + [z] * c_
    return Q(f"A bag contains a total of {tot} {thing}. Of these, {a} are {x}, {b} are {y}, and the rest are {z}. If one of the {thing} is selected at random, what is the probability of selecting a {z} one? (Express your answer as a decimal or fraction, not as a percent.)", F(tot - a - b, tot), F(bag.count(z), len(bag)), kind="number",
             step=f"Find how many are {z}: {tot} − {a} − {b} = {c_}.", trap=f"Divide by all {tot}, not by the {a + b} that are other colors.", full=f"There are {c_} {z} {thing} out of {tot}, so the probability is {_frac(c_, tot)}.", how="Subtracted from the total, then counted the bag one by one.")


@sat(f"{DATA}.probability", 3, "work back from a probability to a count")
@act("math.statistics.probability", 3, "work back from a probability to a count")
def count_from_a_chance(r):
    a, b = r.randrange(6, 30), r.randrange(6, 30)
    p = r.choice([F(1, 4), F(1, 3), F(2, 5), F(3, 5), F(3, 8), F(2, 7), F(1, 5), F(4, 9)])
    x = p * (a + b) / (1 - p)
    if x.denominator != 1 or x < 4 or a == b or x in (a, b):
        return None
    thing, u, v, w = r.choice([("marbles", "red", "blue", "clear"), ("seeds", "pumpkin", "melon", "bean"), ("cards", "history", "science", "music")])
    q = lambda k: F(k, a + b + k)  # noqa: E731
    return Q(f"A box contains {a} {u} {thing}, {b} {v} {thing}, and some {w} {thing}. If one is selected at random, the probability that it is a {w} one is ${num(p)}$. How many {w} {thing} are in the box?", x, only(k for k in range(1, 400) if q(k) == p), ok=WHOLE,
             wrong=[(p * (a + b), f"Takes ${num(p)}$ of the other {thing}, instead of all of them."), (a + b + x, "The total number in the box."), (F(a + b) / (1 - p) * (1 - p), f"The number that are not {w}."), (F(p.numerator), "The top of the fraction only. The probability gives a share, not a count."), (F(p.denominator), "The bottom of the fraction only.")],
             step=f"The other {a + b} {thing} are ${num(1 - p)}$ of the box.", trap=f"The {w} {thing} are part of the total, so the total is not {a + b}.", full=f"${num(1 - p)}$ of the total is {a + b}, so the total is {dec((a + b) / (1 - p))}. Then {dec((a + b) / (1 - p))} − {a + b} = {dec(x)}.", how="Used the share that is left, then tried every count.")


@sat(f"{DATA}.probability", 2, "a condition can take in two rows")
@act("math.statistics.probability", 2, "a condition can take in two rows")
def two_rows_at_once(r):
    n = [[r.randrange(5, 40) for _ in range(2)] for _ in range(4)]
    who, rows, cols, conds, want = r.choice([
        ("the ages of the people at a museum and whether they are members", ["Under 18", "18 to 39", "40 to 64", "65 or older"], ["Member", "Not a member"], [("is at least 40 years old", (2, 3)), ("is under 40 years old", (0, 1))], ("is a member", "is not a member")),
        ("the distances, in miles, that a group of employees travel to work and how they travel", ["Less than 5", "5 to 9", "10 to 19", "20 or more"], ["Car", "Bus"], [("travels at least 10 miles", (2, 3)), ("travels less than 10 miles", (0, 1))], ("travels by car", "travels by bus"))])
    (cond, pick), j = r.choice(conds), r.randrange(2)
    good, d = sum(n[i][j] for i in pick), sum(sum(n[i]) for i in pick)
    tot, col = sum(map(sum, n)), sum(x[j] for x in n)
    noun = "person" if "museum" in who else "employee"
    return Q(f"The table summarizes {who}. One {noun} is selected at random from those in the table. Given that the {noun} {cond}, what is the probability that the {noun} {want[j]}?", _frac(good, d), _frac(sum(n[i][j] for i in pick), sum(n[i][k] for i in pick for k in (0, 1))),
             wrong=[(_frac(good, tot), "Divides by everyone, although the condition leaves out two rows."), (_frac(good, col), f"Divides by everyone who {want[j]}. That answers the question the other way around."), (_frac(n[pick[1]][j], sum(n[pick[1]])), "Uses only one of the two rows that fit the condition."), (_frac(d - good, d), "The probability of the other column."), (_frac(col, tot), "Ignores the condition.")],
             figure={"kind": "table", "columns": ["", *cols, "Total"], "rows": [*[[rows[i], *n[i], sum(n[i])] for i in range(4)], ["Total", sum(x[0] for x in n), sum(x[1] for x in n), tot]]},
             step=f"Two rows fit the condition, with {sum(n[pick[0]])} + {sum(n[pick[1]])} = {d} people.", trap="\"Given that\" sets the bottom number. Use only the rows that fit it.", full=f"In those two rows, {n[pick[0]][j]} + {n[pick[1]][j]} = {good} fit. The probability is {_frac(good, d)}.", how="Added the two rows, then counted the cells again.")


@sat(f"{DATA}.probability", 4, "build the table from percentages")
@act("math.statistics.probability", 4, "build the table from percentages")
def table_from_percentages(r):
    N, p, a, b = r.choice([200, 400, 500, 1000]), r.choice([20, 25, 30, 40, 60]), r.randrange(10, 80, 5), r.randrange(10, 80, 5)
    x, y = F(N * p, 100), F(N * (100 - p), 100)
    u, v = x * a / 100, y * b / 100
    if a == b or not WHOLE(u) or not WHOLE(v) or F(u, u + v).denominator > 40 or F(u, u + v) in (F(a, 100), F(1, 2)):
        return None
    who, one, two_, does, noun = r.choice([("employees at a hospital", "work at night", "work during the day", "take the train to work", "employee"), ("students at a school", "are seniors", "are not seniors", "play a sport", "student"), ("members of a gym", "joined this year", "joined in an earlier year", "take a class", "member")])
    key = F(u, u + v)
    each = [1] * int(u) + [0] * int(v)
    f1 = {"work at night": "works at night", "are seniors": "is a senior", "joined this year": "joined this year"}[one]
    d1 = {"take the train to work": "takes the train to work", "play a sport": "plays a sport", "take a class": "takes a class"}[does]
    return Q(f"Of the {N:,} {who}, {p}% {one} and the rest {two_}. Of those who {one}, {a}% {does}. Of those who {two_}, {b}% {does}. If one {noun} who {d1} is selected at random, what is the probability that this {noun} {f1}?", key, F(sum(each), len(each)), show=m,
             wrong=[(F(a, 100), f"The share of those who {one} who {does}. The question starts from everyone who does."), (F(u, N), f"Divides by all {N:,}, not by those who {does}."), (F(p, 100), "Ignores the condition."), (F(v, u + v), "The probability of the other group."), (F(a, a + b), "Compares the two percentages as if the groups were the same size.")],
             step=f"Turn the percentages into counts: {dec(u)} and {dec(v)} {who.split()[0]} {does}.", trap="The two groups are different sizes, so their percentages cannot be compared directly.", full=f"{p}% of {N:,} is {dec(x)}, and {a}% of {dec(x)} is {dec(u)}. The other {dec(y)} give {b}%, or {dec(v)}. The probability is ${fr(dec(u).replace(',', ''), dec(u + v).replace(',', ''))} = {num(key)}$.", how="Built the counts, then listed everyone who fits the condition.")


# ---- percentages ----
@sat(f"{DATA}.percentages", 1, "write a part as a percent of a whole")
@act("math.essential.rates_percents", 1, "write a part as a percent of a whole")
def what_percent_of(r):
    w, p = r.choice([40, 60, 80, 120, 150, 160, 240, 250, 320, 400]), r.choice([15, 20, 30, 35, 45, 55, 60, 65, 70, 85])
    part = F(w * p, 100)
    if not WHOLE(part) or part == p:
        return None
    a, b = r.choice([("seats in a theater", "were filled"), ("trees in an orchard", "were pruned"), ("orders at a bakery", "were picked up before noon"), ("runners in a race", "finished in under an hour")])
    return Q(f"Of the {w} {a}, {dec(part)} {b}. What percent of the {a.split()[0]} {b}?", p, only(k for k in range(1, 100) if k * w == 100 * part), show=pct,
             wrong=[(100 - p, "The percent that is left over."), (part, "This is the count, not the percent."), (F(w * 100, part) if WHOLE(F(w * 100, part)) else None, "Divides the whole by the part. It should be the part over the whole."), (w - part, "The number left over, not a percent."), (F(p, 10), "Moves the decimal point one place too few."), (F(part, 2) if w != 200 and WHOLE(F(part, 2)) else None, "Treats the whole as 200.")],
             step=f"Divide the part by the whole: {dec(part)} ÷ {w} = {dec(F(p, 100))}.", trap="The number after \"of\" is the whole. It goes on the bottom.", full=f"${fr(dec(part), w)} = {dec(F(p, 100))}$, which is {p}%.", how="Divided, then checked by taking that percent of the whole.")


@sat(f"{DATA}.percentages", 2, "undo a percent change")
@act("math.essential.rates_percents", 2, "undo a percent change")
def price_before_the_sale(r):
    p, d = r.randrange(20, 240, 5), r.choice([10, 15, 20, 25, 30, 40])
    now = F(p * (100 - d), 100)
    if not WHOLE(now):
        return None
    thing = r.choice(["a backpack", "a pair of boots", "a desk lamp", "a guitar", "a tent"])
    return Q(f"After a discount of {d}%, the price of {thing} is {usd(now)}. What was the price, in dollars, before the discount?", p, only(k for k in range(1, 500) if F(k * (100 - d), 100) == now), ok=lambda v: (F(v) * 100).denominator == 1, show=usd,
             wrong=[(now * (100 + d) / 100, f"Adds {d}% of the sale price. The {d}% was taken from the original price."), (now + d, f"Adds {d} dollars instead of undoing {d} percent."), (now * (100 - d) / 100, "Takes the discount off a second time."), (now * 100 / d if WHOLE(now * 100 / d) else None, f"Treats {usd(now)} as the {d}% that was taken off."), (now - d, f"Subtracts {d} dollars.")],
             step=f"The sale price is {100 - d}% of the original price.", trap=f"Raising the sale price by {d}% does not bring back the original, because {d}% of a smaller number is less.", full=f"${dec(F(100 - d, 100))}p = {dec(now)}$, so $p = {p}$.", how="Divided by the share that is left, then tried every whole dollar price.")


@sat(f"{DATA}.percentages", 2, "percent greater than is not percent of")
def percent_greater_than(r):
    p, b = r.choice([120, 130, 140, 150, 160, 175, 180, 210, 225, 240, 250, 275, 320]), r.choice([20, 40, 60, 80, 120, 200])
    a = F(b * (100 + p), 100)
    if not WHOLE(a):
        return None
    return Q(f"The number $a$ is {p}% greater than the number $b$. If $b = {b}$, what is the value of $a$?", a, sum(F(b, 100) for _ in range(100 + p)), kind="number",
             step=f"{p}% greater than $b$ is $b$ plus {p}% of $b$, or {100 + p}% of $b$.", trap=f"{p}% of $b$ is only the increase. The question asks for $b$ and the increase together.", full=f"$a = {dec(F(100 + p, 100))} \\times {b} = {num(a)}$.", how="Multiplied once, then added the hundredths one at a time.")


@sat(f"{DATA}.percentages", 3, "combine percentages of groups of different sizes")
@act("math.essential.rates_percents", 3, "combine percentages of groups of different sizes")
def percent_of_the_whole_group(r):
    p, a, b = r.choice([20, 25, 30, 35, 40, 60, 65, 70, 75, 80]), r.randrange(10, 95, 5), r.randrange(10, 95, 5)
    k = F(p * a + (100 - p) * b, 100)
    if abs(a - b) < 15 or (k * 10).denominator != 1 or k == F(a + b, 2):
        return None
    all_, g, h, does = r.choice([("vehicles that crossed a bridge one day", "cars", "trucks", "paid with a pass"), ("books in a library", "novels", "nonfiction", "were printed after 2000"), ("guests at a hotel", "adults", "children", "ordered breakfast")])
    return Q(f"Of the {all_}, {p}% were {g} and the rest were {h}. If {a}% of the {g} and {b}% of the {h} {does}, what percent of all the {all_.split()[0]} {does}?", k, sum(F(a if i < p else b, 100) for i in range(100)), show=pct,
             wrong=[(F(a + b, 2), "Averages the two percentages, as if the groups were the same size."), (F(p * a, 100), f"Counts only the {g}."), (F((100 - p) * b, 100), f"Counts only the {h}."), (F(p * b + (100 - p) * a, 100), "Matches each percentage with the wrong group."), (a + b if a + b < 100 else None, "Adds percentages of two different wholes.")],
             step=f"Start with 100 {all_.split()[0]}: {p} {g} and {100 - p} {h}.", trap="The larger group counts for more, so the answer is not halfway between the two percentages.", full=f"{a}% of {p} is {dec(F(p * a, 100))}, and {b}% of {100 - p} is {dec(F((100 - p) * b, 100))}. Together that is {dec(k)} out of 100, or {dec(k)}%.", how="Weighted the two percentages, then added up 100 cases.")


# ---- one-variable data ----
@sat(f"{DATA}.one_variable_data", 2, "read a box plot")
@act("math.statistics.center_spread", 2, "read a box plot")
def two_box_plots(r):
    def box():
        lo = r.randrange(5, 35, 5)
        a, b, c_, d = (r.choice([5, 10, 15, 20]) for _ in range(4))
        return [lo, lo + a, lo + a + b, lo + a + b + c_, lo + a + b + c_ + d]
    A, B = box(), box()
    med, iqr, rng = (lambda x: x[2]), (lambda x: x[3] - x[1]), (lambda x: x[4] - x[0])
    if med(A) == med(B) or iqr(A) == iqr(B) or rng(A) == rng(B) or (iqr(A) > iqr(B)) == (rng(A) > rng(B)):
        return None
    n1, n2, title, unit = r.choice([("Route 1", "Route 2", "the times of trips on two bus routes", "Minutes"), ("Class P", "Class Q", "the scores of two classes on a quiz", "Points"), ("Bakery X", "Bakery Y", "the numbers of loaves two bakeries sold each day last month", "Loaves")])
    ask = r.choice(["median", "interquartile range", "range"])
    f = {"median": med, "interquartile range": iqr, "range": rng}
    S = lambda k: f"The {k} for {n1 if f[k](A) > f[k](B) else n2} is greater than the {k} for {n2 if f[k](A) > f[k](B) else n1}."  # noqa: E731
    Z = lambda k: f"The {k} for {n2 if f[k](A) > f[k](B) else n1} is greater than the {k} for {n1 if f[k](A) > f[k](B) else n2}."  # noqa: E731
    v = {k: (f[k](A), f[k](B)) for k in f}
    others = [k for k in f if k != ask]
    truth = {S(k): True for k in f} | {Z(k): False for k in f}
    opts = [S(ask), *[Z(k) for k in others], f"The {others[0]} is the same for both."]
    return Q(f"The box plots summarize {title}. Which statement about the two data sets is true?", S(ask), only(o for o in opts if truth.get(o)),
             wrong=[*[(Z(k), f"The {k} is {v[k][0]} for {n1} and {v[k][1]} for {n2}.") for k in others], (opts[-1], f"The {others[0]} is {v[others[0]][0]} for {n1} and {v[others[0]][1]} for {n2}.")],
             figure={"kind": "chart", "type": "box", "categories": [n1, n2], "series": [{"data": [dict(zip(("min", "q1", "median", "q3", "max"), x)) for x in (A, B)]}], "y": {"label": unit, "min": 0, "step": 5}},
             step="Read the line inside each box for the median, the ends of the box for the interquartile range, and the ends of the whiskers for the range.", trap="A plot that is longer overall can still have the shorter box.",
             full=f"Medians: {v['median'][0]} and {v['median'][1]}. Interquartile ranges: {v['interquartile range'][0]} and {v['interquartile range'][1]}. Ranges: {v['range'][0]} and {v['range'][1]}. Each pair is in the order {n1}, {n2}.", how="Computed all three measures for both plots and tested every choice.")


@sat(f"{DATA}.one_variable_data", 2, "find a median from frequencies")
@act("math.essential.average_median", 2, "find a median from frequencies")
def median_from_the_bars(r):
    start = r.choice([0, 1, 2])
    vals, fq = [start + i for i in range(6)], [r.randrange(1, 9) for _ in range(6)]
    n = sum(fq)
    if n % 2 == 0 or not 15 <= n <= 33:
        return None
    data = [v for v, k in zip(vals, fq) for _ in range(k)]
    med = data[n // 2]
    run = 0
    for v, k in zip(vals, fq):
        run += k
        if run > n // 2:
            break
    mode = vals[fq.index(max(fq))]
    if fq.count(max(fq)) > 1 or med == mode:
        return None
    who, x = r.choice([("students in a class", "Number of siblings"), ("families on a street", "Number of pets"), ("players on a team", "Number of goals this season")])
    return Q(f"The bar graph shows the distribution of the {x[0].lower() + x[1:]} for the {n} {who}. What is the median {x[0].lower() + x[1:]}?", med, v, ok=WHOLE,
             wrong=[(mode, "The most common value, which is the mode."), (vals[2] if vals[2] != med else vals[3], "The middle of the labels on the axis, without counting the people."), (sorted(fq)[3], "The middle of the bar heights, not of the values."), (max(fq), "The height of the tallest bar."), (med + 1, "Counts past the middle person."), (med - 1, "Stops before the middle person."), (vals[-1] - vals[0], "The range of the values.")],
             figure={"kind": "chart", "type": "bar", "categories": vals, "series": [{"data": fq}], "x": {"label": x}, "y": {"label": f"Number of {who.split()[0]}", "min": 0, "step": 1}},
             step=f"With {n} values in order, the median is the {n // 2 + 1}{'th' if (n // 2 + 1) % 10 not in (1, 2, 3) or n // 2 + 1 in (11, 12, 13) else {1: 'st', 2: 'nd', 3: 'rd'}[(n // 2 + 1) % 10]} one.", trap="Each bar stands for many people. Count through the bars, not along the axis.",
             full=f"Add the bars from the left until the total reaches {n // 2 + 1}: {', '.join(str(sum(fq[:i + 1])) for i in range(vals.index(med) + 1))}. That happens at {med}.", how="Added the bars, then wrote out every value and took the middle one.")


@sat(f"{DATA}.one_variable_data", 3, "standard deviation measures distance from the mean")
@act("math.statistics.center_spread", 3, "standard deviation measures distance from the mean")
def which_spreads_more(r):
    c0 = r.randrange(4, 30)
    step = r.choice([1, 2, 5])
    vals = [c0 + step * i for i in range(5)]
    k, j = r.randrange(6, 13), r.randrange(1, 5)
    mid = r.randrange(2, 6)
    near, far = [j, mid, k, mid, j], [k, mid, j, mid, k]
    if near == far or j >= mid:
        return None
    sw = r.random() < .5
    A, B = (far, near) if sw else (near, far)
    var = lambda fq: sum(f * (v - vals[2]) ** 2 for v, f in zip(vals, fq)) / F(sum(fq))  # noqa: E731
    big = "A" if var(A) > var(B) else "B"
    T = {"m": "The means are equal", "s": "standard deviation"}
    S = [f"The means are equal, and the standard deviation of data set {x} is greater." for x in ("A", "B")] + ["The means are equal, and the standard deviations are equal.", f"The mean and the standard deviation of data set {'A' if big == 'A' else 'B'} are both greater."]
    key = S["AB".index("A" if sw else "B")]
    return Q("The frequency table shows the distributions of two data sets, A and B. Which statement correctly compares the two data sets?", key, S["AB".index(big)],
             wrong=[(S["AB".index("B" if sw else "A")], "Most values in this data set are at or near the mean, so its standard deviation is smaller."), (S[2], "The two data sets have the same values listed, but not the same number of each."), (S[3], f"Both tables are symmetric around {vals[2]}, so the means are equal.")],
             figure={"kind": "table", "columns": ["Value", "Frequency in data set A", "Frequency in data set B"], "rows": [[v, x, y] for v, x, y in zip(vals, A, B)]},
             step=f"Both sets are symmetric around {vals[2]}, so both means are {vals[2]}.", trap="Standard deviation depends on how far the values are from the mean, not on how many different values there are.", full=f"In data set {big}, more of the values are at {vals[0]} and {vals[4]}, the farthest from the mean. That makes its standard deviation greater.", how="Compared the shapes, then computed both variances.")


@sat(f"{DATA}.one_variable_data", 3, "find the interval that holds the median")
@act("math.statistics.center_spread", 3, "find the interval that holds the median")
def median_in_an_interval(r):
    w, s = r.choice([5, 6, 10]), r.choice([1, 10, 20])
    fq = [r.randrange(2, 12) for _ in range(5)]
    n = sum(fq)
    iv = [(s + w * i, s + w * (i + 1) - 1) for i in range(5)]
    data = sorted(i for i, k in enumerate(fq) for _ in range(k))
    at = data[n // 2]
    run = next(i for i in range(5) if sum(fq[: i + 1]) > n // 2)
    if n % 2 == 0 or at == 2 or fq.count(max(fq)) > 1 or fq.index(max(fq)) == at:
        return None
    val = lambda i: iv[i][0] + w // 2  # noqa: E731
    who, x = r.choice([("trees in a grove", "Height (feet)"), ("schools in a district", "Number of teachers"), ("films at a festival", "Length (minutes)")])
    x2 = {"Length (minutes)": "length, in minutes,", "Height (feet)": "height, in feet,"}.get(x, x[0].lower() + x[1:])
    left = [i for i in range(5) if i not in (at,)]
    why = {2: "In the middle row of the table, but the rows do not hold equal numbers.", fq.index(max(fq)): "In the row with the greatest frequency, which is not where the middle value falls."}
    return Q(f"The table summarizes the {x2} for each of the {n} {who}. Which of the following could be the median {x2} for these {who.split()[0]}?", val(at), val(run),
             wrong=[(val(i), why.get(i, f"In this row, {'fewer than' if i < at else 'more than'} half of the {who.split()[0]} have already been counted {'by the end' if i < at else 'before it starts'}.")) for i in left],
             figure={"kind": "table", "columns": [x, f"Number of {who.split()[0]}"], "rows": [[f"{a} to {b}", k] for (a, b), k in zip(iv, fq)]},
             step=f"The median of {n} values is value number {n // 2 + 1} when they are in order.", trap="The median is not simply in the middle row. Count down the frequencies.", full=f"Adding the frequencies gives {', '.join(str(sum(fq[: i + 1])) for i in range(at + 1))}. Value number {n // 2 + 1} is in the row from {iv[at][0]} to {iv[at][1]}, and only {val(at)} is in that row.", how="Added the frequencies, then listed the row of every value.")


@sat(f"{DATA}.one_variable_data", 2, "adding the same amount to every value")
def every_value_shifted(r):
    xs = sorted(r.sample(range(12, 60), 5))
    d = r.randrange(3, 12)
    if sum(xs) % 5:
        return None
    thing = r.choice(["prices, in dollars, of five tickets", "ages, in years, of five cousins", "masses, in kilograms, of five crates"])
    S = lambda a, b: f"The mean {a}, and the standard deviation {b}."  # noqa: E731
    up, stay = f"increases by {d}", "stays the same"
    mean = lambda v: F(sum(v), len(v))  # noqa: E731
    var = lambda v: sum((x - mean(v)) ** 2 for x in v)  # noqa: E731
    ys = [x + d for x in xs]
    return Q(f"The {thing} are {', '.join(map(str, xs))}. A second data set is made by adding {d} to each of these values. How do the mean and the standard deviation change from the first data set to the second?", S(up, stay), S(f"increases by {mean(ys) - mean(xs)}", stay if var(xs) == var(ys) else up),
             wrong=[(S(up, up), "Every value moves together, so the distances between them do not change."), (S(stay, up), "This is the wrong way around. The values move, and their spread does not."), (S(stay, stay), f"Each value is {d} greater, so the mean is {d} greater.")],
             step=f"Each value moves up by {d}, so the mean moves up by {d}.", trap="Standard deviation measures distances from the mean, and those distances stay the same.", full=f"The mean goes from {num(mean(xs))} to {num(mean(ys))}. Each value is as far from the new mean as it was from the old one, so the standard deviation does not change.", how="Reasoned from the shift, then computed the mean and the variance of both sets.")


# ---- two-variable data ----
def _gaps(r, n, spread):
    """Gaps between n evenly spaced points and a line that make the line their exact line of best fit, or None."""
    for _ in range(6000):
        d = [r.choice(spread) for _ in range(n)]
        if sum(d) == 0 and sum(i * v for i, v in enumerate(d)) == 0:
            return d
    return None


@sat(f"{DATA}.two_variable_data", 2, "say what the slope of a model means")
@act("math.statistics.two_variable", 2, "say what the slope of a model means")
def slope_in_words(r):
    k, b = r.choice([2, 3, 4, 5, 6]), r.randrange(10, 40, 5)
    y, x, xs, one, unit, title = r.choice([("height, in centimeters, of a plant", "weeks after planting", range(1, 9), "week", "centimeters", "Height (centimeters)"), ("daily sales, in hundreds of dollars, at a shop", "days after opening", range(1, 9), "day", "hundred dollars", "Sales (hundreds of dollars)"), ("depth, in inches, of snow at a lodge", "hours after midnight", range(1, 9), "hour", "inches", "Snow depth (inches)")])
    off = _gaps(r, 8, [-3, -2, -1, 1, 2, 3])
    if off is None:
        return None
    pts = [(x_, k * x_ + b + d) for x_, d in zip(xs, off)]
    key = f"The {y.split(',')[0]} is predicted to increase by {k} {unit} each {one}."
    rise = F((k * 7 + b) - (k * 2 + b), 5)
    return Q(f"The scatterplot shows the {y}, at eight times, where $x$ is the number of {x}. The line of best fit $y = {lin(k, b)}$ is also shown. What is the best interpretation of {k} in this context?", key, f"The {y.split(',')[0]} is predicted to increase by {num(rise)} {unit} each {one}.",
             wrong=[(f"The {y.split(',')[0]} is predicted to be {k} {unit} when $x = 0$.", f"The value when $x = 0$ is the constant, {b}."), (f"The {y.split(',')[0]} is predicted to increase by {b} {unit} each {one}.", f"{b} is the starting value, not the rate."), (f"It is predicted to take {k} {one}s for the {y.split(',')[0]} to increase by 1 {unit.rstrip('s') if unit != 'inches' else 'inch'}.", "Turns the rate upside down.")],
             figure={"kind": "plot", "functions": [{"expr": f"{k}*x + {b}"}], "points": [{"x": x_, "y": y_} for x_, y_ in pts], "x": {"min": 0, "max": 9, "step": 1, "label": x.split()[0].capitalize()}, "y": {"min": 0, "max": (max(p[1] for p in pts) // 10 + 1) * 10, "step": 10 if k > 3 else 5, "label": title}},
             step=f"{k} multiplies $x$, so it is the change in $y$ for each increase of 1 in $x$.", trap="The slope is a rate. The constant is the starting value.", full=f"When $x$ goes up by 1 {one}, the predicted value goes up by {k} {unit}.", how="Named the slope, then checked it from two points on the line.")


@sat(f"{DATA}.two_variable_data", 1, "choose a model that fits a scatterplot")
@act("math.statistics.two_variable", 1, "choose a model that fits a scatterplot")
def model_for_the_points(r):
    k, up = r.choice([F(1, 2), F(4, 5), F(9, 10), F(11, 10), F(3, 2)]), r.random() < .5
    b = r.choice([F(7, 5), F(2), F(23, 10), F(5, 2)]) if up else k * 9 + r.choice([F(3, 5), F(4, 5), F(6, 5)])
    s = k if up else -k
    pts = [(x, s * x + b + F(r.choice([-5, -4, -2, 2, 4, 5]), 10)) for x in range(1, 10)]
    ymax = int(max(p[1] for p in pts)) + 2
    e = lambda c0, c1: f"$y = {dec(c0)} {'+' if c1 > 0 else '-'} {dec(abs(c1))}x$"  # noqa: E731
    opts = [((b, s), ""), ((b, -s), "Has the slope going the wrong way."), ((k, b if up else -b), "Swaps the slope and the $y$-intercept."), ((k, -b if up else b), "Swaps the slope and the $y$-intercept, and the slope goes the wrong way.")]
    err = lambda t: sum((y - t[0] - t[1] * x) ** 2 for x, y in pts)  # noqa: E731
    if abs(b - k) < 1:
        return None
    return Q("The scatterplot shows the relationship between two variables, $x$ and $y$. Which of the following equations is the most appropriate linear model for the data shown?", e(b, s), e(*min((t for t, _ in opts), key=err)), wrong=[(e(*t), w) for t, w in opts[1:]],
             figure={"kind": "plot", "points": [{"x": x, "y": float(y)} for x, y in pts], "x": {"min": 0, "max": 10, "step": 1}, "y": {"min": 0, "max": ymax, "step": 1 if ymax < 14 else 2}},
             step=f"The points {'rise' if up else 'fall'} from left to right, so the slope is {'positive' if up else 'negative'}.", trap="In these choices the constant comes first. The number next to $x$ is the slope.", full=f"The pattern would meet the $y$-axis near {dec(b)} and changes by about {dec(s)} for each step to the right. That is {e(b, s)}.", how="Read the direction and the intercept, then measured how far every choice is from the points.")


@sat(f"{DATA}.two_variable_data", 1, "compare points with a line of best fit")
@act("math.statistics.two_variable", 1, "compare points with a line of best fit")
def points_above_the_line(r):
    k, b, n = r.choice([1, 2, 3]), r.randrange(4, 14, 2), r.choice([9, 10, 11])
    off = _gaps(r, n, [-4, -3, -2, 2, 3, 4])
    if off is None:
        return None
    pts = [(x + 1, k * (x + 1) + b + d) for x, d in enumerate(off)]
    up = sum(d > 0 for d in off)
    ask = r.random() < .5
    key = up if ask else n - up
    if not 2 <= key <= n - 2 or 2 * key == n:
        return None
    return Q(f"The scatterplot shows the relationship between two variables, $x$ and $y$. A line of best fit is also shown. For how many of the {n} data points is the actual $y$-value {'greater' if ask else 'less'} than the $y$-value predicted by the line of best fit?", key, sum((y > k * x + b) == ask for x, y in pts), ok=WHOLE,
             wrong=[(n - key, f"Counts the points {'below' if ask else 'above'} the line."), (n, "Counts all the points."), (key + 1, "Counts one point that is on the other side of the line."), (key - 1, "Misses one of the points."), (abs(2 * key - n), "The difference between the two counts.")],
             figure={"kind": "plot", "functions": [{"expr": f"{k}*x + {b}"}], "points": [{"x": x, "y": y} for x, y in pts], "x": {"min": 0, "max": n + 1, "step": 1}, "y": {"min": 0, "max": (max(p[1] for p in pts) // 5 + 1) * 5, "step": 5}},
             step=f"A point {'above' if ask else 'below'} the line has a {'greater' if ask else 'smaller'} $y$-value than the line predicts.", trap="Compare each point with the line straight above or below it.", full=f"{key} of the {n} points are {'above' if ask else 'below'} the line.", how="Counted from the gaps, then compared every point with the line.")


@sat(f"{DATA}.two_variable_data", 2, "tell linear change from exponential change")
@act("math.functions.exponential_log", 2, "tell linear change from exponential change")
def linear_or_exponential(r):
    p, a = r.choice([3, 4, 5, 6, 8, 12]), r.randrange(20, 90, 5) * 100
    share, grow = r.random() < .5, r.random() < .5
    thing, unit = r.choice([("The value of a machine", "dollars"), ("The population of a town", "people"), ("The number of members of a website", "members")])
    amt = a * p // 100
    vals = [F(a)]
    for _ in range(3):
        vals.append(vals[-1] * (100 + (p if grow else -p)) / 100 if share else vals[-1] + (amt if grow else -amt))
    exp_ = vals[1] / vals[0] == vals[2] / vals[1]
    name = lambda g, e: f"{'Increasing' if g else 'Decreasing'} {'exponential' if e else 'linear'}"  # noqa: E731
    by = f"{p}% of its value the year before" if share else f"{amt:,} {unit}"
    st = f"{thing} is {a:,} {'dollars ' if unit == 'dollars' else ''}at the start of a study and {'increases' if grow else 'decreases'} each year by {by}."
    why = {(grow, not share): f"The change each year is {'a percent of the current value, so the amount of change is not constant' if share else 'the same amount, so the graph is a line'}.", (not grow, share): f"The value goes {'up' if grow else 'down'} each year.", (not grow, not share): f"The value goes {'up' if grow else 'down'} each year, and the kind of change is wrong as well."}
    return Q(f"{st} Which type of function best models the relationship between the value and the number of years since the start of the study?".replace("the value and", {"dollars": "the value of the machine and", "people": "the population and", "members": "the number of members and"}[unit]), name(grow, share), name(vals[1] > vals[0], exp_), wrong=[(name(*g), w) for g, w in why.items()],
             step="A constant percent change is exponential." if share else "A constant amount of change is linear.", trap="Look at what stays the same each year: the amount or the percent.", full=f"The first few values are {', '.join(dec(v) if v.denominator == 1 else f'about {float(v):,.0f}' for v in vals)}. " + (f"Each is {100 + (p if grow else -p)}% of the one before, so the model is exponential." if share else f"Each differs from the one before by {amt:,}, so the model is linear."), how="Read the wording, then computed the first values and compared their ratios.")


# ---- ratios, rates, units ----
@sat(f"{DATA}.ratios_rates", 2, "use density to connect mass and volume")
@act("math.essential.measurement", 3, "use density to connect mass and volume")
def mass_of_a_block(r):
    a, b, c_ = r.randrange(2, 11), r.randrange(2, 11), r.randrange(3, 13)
    d, name = r.choice([(F(27, 10), "aluminum"), (F(19, 10), "brick"), (F(5, 2), "glass"), (F(12, 5), "concrete"), (F(9, 10), "ice"), (F(1, 2), "pine")])
    v = a * b * c_
    k = d * v
    if len({a, b, c_}) < 3:
        return None
    return Q(f"A solid block of {name} is a rectangular prism with a length of {c_} centimeters, a width of {b} centimeters, and a height of {a} centimeters. The density of the {name} is {dec(d)} grams per cubic centimeter. What is the mass, in grams, of the block?", k, sum(d for _ in range(v)), ok=lambda x: (F(x) * 10).denominator == 1, show=dec,
             wrong=[(v, "The volume in cubic centimeters. The density still has to be used."), (d * (a + b + c_), "Adds the three lengths instead of multiplying them."), (F(v) / d, "Divides by the density. Grams per cubic centimeter times cubic centimeters gives grams."), (d * 2 * (a * b + b * c_ + a * c_), "Uses the surface area instead of the volume."), (d * b * c_, "Uses the area of one face instead of the volume.")],
             step="Mass is density times volume.", trap="Follow the units: grams per cubic centimeter times cubic centimeters gives grams.", full=f"The volume is {c_} × {b} × {a} = {v:,} cubic centimeters. The mass is {dec(d)} × {v:,} = {dec(k)} grams.", how="Multiplied, then added up one cubic centimeter at a time.")


@sat(f"{DATA}.ratios_rates", 2, "keep a ratio the same when one part changes")
def more_of_the_same_mix(r):
    a, b, k = r.randrange(2, 12), r.randrange(4, 17), r.randrange(3, 19)
    d, W = F(a * k, b), 3 * b
    if a == b or (d * 10).denominator != 1 or d == k:
        return None
    x, y, unit, what = r.choice([("blue paint", "white paint", "liters", "shade"), ("cement", "sand", "kilograms", "mix"), ("syrup", "water", "cups", "flavor")])
    new = F(a, b) * (W + k) - F(a, b) * W
    return Q(f"A mixture is made with {a} {unit} of {x} for every {b} {unit} of {y}. After the mixture is made, {k} more {unit} of {y} are added by mistake. How many more {unit} of {x} must be added to bring back the original ratio?", d, new, kind="number",
             step=f"The amount of {x} is always ${fr(a, b)}$ of the amount of {y}, so the added amounts must be in the same ratio.", trap=f"Adding {k} {unit} of each would change the ratio.", full=f"${fr(a, b)} \\times {k} = {num(d)}$, so {dec(d)} more {unit} of {x} are needed.", how="Scaled the added amount, then compared the two mixtures at an actual size.")


@sat(f"{DATA}.ratios_rates", 2, "change both units of a rate")
@act("math.essential.rates_percents", 2, "change both units of a rate")
def two_units_of_speed(r):
    who, dist, big, small, v = r.choice([("A train", "miles", 5280, "feet", r.randrange(15, 165, 15)), ("A drone", "kilometers", 1000, "meters", r.randrange(9, 100, 9)), ("A bird", "kilometers", 1000, "meters", r.randrange(27, 130, 9))])
    k = F(v * big, 3600)
    if (k * 10).denominator != 1:
        return None
    return Q(f"{who} moving at a constant speed covers {v} {dist} in 1 hour. How many {small} does it cover each second? (1 {dist[:-1]} = {big:,} {small})", k, only(F(s, 10) for s in range(1, 4000) if s * 360 == v * big), show=dec, ok=lambda x: (F(x) * 10).denominator == 1,
             wrong=[(F(v * big, 60), "Divides by 60 once. That gives the distance covered in a minute."), (F(v * 60 * 60, big), "Turns the conversion upside down."), (F(v * big, 360), "Divides by 360. An hour has 60 × 60 = 3,600 seconds."), (F(v), "The number of " + dist + " in an hour, with no units changed."), (F(v * big), "The distance covered in an hour, not in a second.")],
             step=f"Change {dist} to {small}, and hours to seconds: 1 hour is 3,600 seconds.", trap="There are 60 minutes in an hour and 60 seconds in each, so divide by 3,600, not by 60.", full=f"{v} × {big:,} = {v * big:,} {small} in an hour. {v * big:,} ÷ 3,600 = {dec(k)} {small} per second.", how="Converted both units, then checked by converting back.")
