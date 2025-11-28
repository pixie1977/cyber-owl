import spacy
from chatterbot import languages
from chatterbot.conversation import Statement
from chatterbot.logic import LogicAdapter
from chatterbot.utils import get_model_for_language

from utils.Utils import Utils


class SowaTimeLogicAdapter(LogicAdapter):
    """
    The TimeLogicAdapter returns the current time.

    :kwargs:
        * *positive* (``list``) --
          The time-related questions used to identify time questions about the current time.
          Defaults to a list of English sentences.
        * *language* (``str``) --
          The language for the spacy model. Defaults to English.
    """

    def __init__(self, chatbot, **kwargs):
        super().__init__(chatbot, **kwargs)

        # TODO / FUTURE: Switch `positive` to `patterns` for more accurate naming
        phrases = kwargs.get('positive', [
            'сколько время?',
            'который час?',
            'скажи время?',
            'сколько времени?',
        ])

        language = kwargs.get('language', languages.RUS)

        model = get_model_for_language(language)

        self.nlp = spacy.load(model)

        # Set up rules for spacy's rule-based matching
        # https://spacy.io/usage/rule-based-matching

        self.matcher = spacy.matcher.PhraseMatcher(self.nlp.vocab)

        patterns = [self.nlp.make_doc(text) for text in phrases]

        # Add the patterns to the matcher
        self.matcher.add('SowaTimeLogicAdapterList', patterns)

    def process(self, statement: Statement, additional_response_selection_parameters: dict = None) -> Statement:

        # Check if the input statement contains a time-related question
        doc = self.nlp(statement.text)

        matches = self.matcher(doc)

        self.chatbot.logger.info('SowaTimeLogicAdapter detected {} matches'.format(len(matches)))

        confidence = 0
        if matches:
            confidence = 1
        text = Utils.time_as_words()
        response = Statement(text=text)
        response.confidence = confidence
        return response
